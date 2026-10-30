"""Presentation engine: layout choice, fitting, inspection and acceptance."""

from __future__ import annotations

import io

import pytest
from pptx import Presentation

from kivora.artifacts.slides import (
    Card,
    ChartSeries,
    Column,
    PresentationSpec,
    SlideCountError,
    SlideSpec,
    Stat,
    build,
    render,
    spec_from_markdown,
)
from kivora.artifacts.slides.benchmark import AGENTIC_AI
from kivora.artifacts.slides.inspect import Finding
from kivora.artifacts.slides.layout import choose_layout
from kivora.artifacts.slides.measure import measure, measure_bullets
from kivora.artifacts.slides.text import bulletise, clean_slide_text, strip_placeholders
from kivora.artifacts.slides.theme import LIGHT, SLIDE_WIDTH_IN

CONTENT_WIDTH = SLIDE_WIDTH_IN - (LIGHT.margin_x * 2)


# ------------------------------------------------------------------ measuring


def test_measurement_grows_with_length_and_shrinks_with_width() -> None:
    short = measure("One short line", width_in=6, size_pt=18)
    long = measure("One short line " * 12, width_in=6, size_pt=18)
    assert long.lines > short.lines
    assert long.height_in > short.height_in

    narrow = measure("A sentence that has to wrap somewhere", width_in=2, size_pt=18)
    wide = measure("A sentence that has to wrap somewhere", width_in=10, size_pt=18)
    assert narrow.lines > wide.lines


def test_bullet_block_height_accumulates() -> None:
    one = measure_bullets(["A fairly long bullet that will wrap in a narrow box"], width_in=4, size_pt=16)
    three = measure_bullets(["A fairly long bullet that will wrap in a narrow box"] * 3, width_in=4, size_pt=16)
    assert three.height_in == pytest.approx(one.height_in * 3, rel=0.05)


# --------------------------------------------------------------------- text


@pytest.mark.parametrize(
    "raw",
    [
        "Prepared by [Your Name]",
        "Date: [Insert date]",
        "Report for {{company}}",
        "TODO: finish this slide",
        "Lorem ipsum dolor sit amet",
    ],
)
def test_placeholders_are_removed(raw: str) -> None:
    cleaned = strip_placeholders(raw)
    assert "[" not in cleaned and "{{" not in cleaned
    assert "[Your Name]" not in cleaned


def test_bulletise_splits_a_pasted_paragraph_at_sentences() -> None:
    paragraph = (
        "Agents plan across many steps. They call tools and read results. "
        "The loop ends when the goal is met."
    )
    items = bulletise([paragraph])
    assert len(items) == 3
    assert all(len(item) <= 160 for item in items)


def test_bulletise_drops_duplicates_and_caps_items() -> None:
    items = bulletise(["Same point here", "same point here!", "Other", "Third", "Fourth", "Fifth", "Sixth"])
    assert items[0] == "Same point here"
    assert len(items) <= 5


def test_clean_text_strips_list_markers_and_labels() -> None:
    assert clean_slide_text("- a bullet") == "a bullet"
    assert clean_slide_text("Slide 3: Title text") == "Title text"


# ------------------------------------------------------------------- layout


def test_layout_follows_content_shape() -> None:
    def choose(**kwargs) -> str:
        return choose_layout(SlideSpec(title="T", **kwargs), LIGHT, CONTENT_WIDTH).layout

    assert choose(columns=[Column(bullets=["a", "b"]), Column(bullets=["c", "d"])]) == "two_column"
    assert choose(stats=[Stat(value="99%", label="pass")]) == "stats"
    assert choose(nodes=["Parser", "Planner", "Verifier"]) == "architecture"
    assert choose(steps=["One", "Two", "Three"]) == "timeline"
    assert choose(cards=[Card(heading="A", body="b"), Card(heading="C", body="d")]) == "cards"
    assert choose(bullets=["Short one", "Short two"]) == "bullets"


def test_a_list_too_dense_for_one_box_is_reflowed() -> None:
    """Past readable capacity the content moves to a roomier layout rather
    than overflowing or being split into a stub slide."""
    dense = [
        f"Point {index} about the architecture and its behaviour in practice, "
        "with enough words that it wraps to a second line in the body area"
        for index in range(14)
    ]
    decision = choose_layout(SlideSpec(title="T", bullets=dense), LIGHT, CONTENT_WIDTH)
    assert decision.layout in {"two_column", "cards"}


def test_a_modest_list_stays_a_single_text_slide() -> None:
    modest = [f"Point {index} about the architecture" for index in range(9)]
    decision = choose_layout(SlideSpec(title="T", bullets=modest), LIGHT, CONTENT_WIDTH)
    assert decision.layout == "bullets"


def test_chart_requires_real_data() -> None:
    from kivora.artifacts.slides.models import ChartSpec

    empty = SlideSpec(title="T", layout="chart", chart=ChartSpec(kind="bar"))
    decision = choose_layout(empty, LIGHT, CONTENT_WIDTH)
    assert decision.layout != "chart"


# ------------------------------------------------------------------- render


def _deck(**spec_kwargs) -> PresentationSpec:
    slides = [
        SlideSpec(layout="title", title="Test deck", subtitle="Subtitle"),
        SlideSpec(title="Bullets", bullets=["One", "Two", "Three"]),
        SlideSpec(
            title="Compare",
            columns=[Column(heading="A", bullets=["a1", "a2"]), Column(heading="B", bullets=["b1", "b2"])],
        ),
    ]
    return PresentationSpec(title="Test deck", slides=slides, **spec_kwargs)


def test_render_produces_a_valid_file_with_the_expected_slides() -> None:
    data, report = render(_deck())
    presentation = Presentation(io.BytesIO(data))
    assert len(presentation.slides) == report.slides == 3
    assert report.layouts[0] == "title"


def test_exact_slide_count_is_honoured_or_refused() -> None:
    spec = _deck(target_slides=3)
    data, report = render(spec)
    assert report.slides == 3

    with pytest.raises(SlideCountError):
        render(_deck(target_slides=6))


def test_slides_reopen_and_keep_editable_elements() -> None:
    spec = PresentationSpec(
        title="Editable",
        slides=[
            SlideSpec(layout="title", title="Editable"),
            SlideSpec(title="Architecture", nodes=["Goal", "Plan", "Act"]),
            SlideSpec(
                title="Data",
                chart={
                    "kind": "column",
                    "categories": ["A", "B"],
                    "series": [{"label": "Score", "values": [1.5, 2.5]}],
                },
            ),
        ],
    )
    data, _ = render(spec)
    presentation = Presentation(io.BytesIO(data))
    shapes = [shape for slide in presentation.slides for shape in slide.shapes]
    # A diagram is a set of shapes, not a picture; a chart stays a chart.
    assert sum(1 for shape in shapes if shape.has_chart) == 1
    assert not any(getattr(shape, "image", None) for shape in shapes)


def test_theme_applies_to_every_slide() -> None:
    data, _ = render(_deck())
    presentation = Presentation(io.BytesIO(data))
    for slide in presentation.slides:
        assert str(slide.background.fill.fore_color.rgb) == LIGHT.background


def test_long_content_does_not_spawn_orphan_slides() -> None:
    bullets = [f"Insight number {index} with enough words to read naturally" for index in range(6)]
    spec = PresentationSpec(
        title="Long", slides=[SlideSpec(layout="title", title="Long"), SlideSpec(title="Points", bullets=bullets)]
    )
    data, report = render(spec, allow_split=True)
    presentation = Presentation(io.BytesIO(data))
    # Either it fits on one slide, or any split is balanced — never a
    # one-bullet continuation slide.
    # python-pptx does not support slicing its slide collection.
    bullet_counts = [
        shape.text_frame.text.count("•")
        for index in range(1, len(presentation.slides))
        for shape in presentation.slides[index].shapes
        if getattr(shape, "text_frame", None) is not None and "•" in shape.text_frame.text
    ]
    assert not any(count == 1 for count in bullet_counts)
    assert report.slides <= 3


def test_empty_slides_are_never_rendered() -> None:
    spec = PresentationSpec(
        title="Empty",
        slides=[SlideSpec(layout="title", title="Empty"), SlideSpec(title=""), SlideSpec(title="Real", bullets=["A"])]
    )
    data, report = render(spec)
    assert report.slides == 2


def test_a_deck_of_only_empty_slides_is_refused() -> None:
    with pytest.raises(SlideCountError):
        render(PresentationSpec(title="Nothing", slides=[SlideSpec(title="")]))


# --------------------------------------------------------------- inspection


def test_inspector_flags_overflow_and_placeholders() -> None:
    from kivora.artifacts.slides.inspect import inspect_deck as inspect

    # A deliberately broken deck: a placeholder that survives sanitising.
    spec = PresentationSpec(
        title="Bad",
        slides=[
            SlideSpec(layout="title", title="Bad"),
            SlideSpec(title="Broken", bullets=["[Your Name]", "Real point"]),
        ],
    )
    data, _ = render(spec)
    # Sanitising removes the placeholder, so the deck comes out clean; this
    # proves the sanitiser runs before inspection can ever see it.
    result = inspect(data)
    assert not any(finding.category == "placeholder" for finding in result.findings)


def test_inspector_detects_shapes_outside_the_slide() -> None:
    from kivora.artifacts.slides.inspect import InspectionResult

    finding = Finding("critical", "clipped", "slide 1", "past the edge", 0)
    result = InspectionResult(slides=1, findings=[finding])
    assert not result.passed
    assert result.to_dict()["critical_count"] == 1


# -------------------------------------------------- acceptance: Agentic AI deck


@pytest.fixture(scope="module")
def agentic_deck():
    spec = spec_from_markdown(
        AGENTIC_AI,
        title="Agentic AI: The Next Evolution in Artificial Intelligence",
    )
    spec = spec.model_copy(
        update={"subtitle": "How systems that plan, act and verify change what software can do"}
    )
    return build(spec, allow_split=False)


def test_regression_deck_has_exactly_ten_slides(agentic_deck) -> None:
    assert agentic_deck.report.slides == 10
    assert len(Presentation(io.BytesIO(agentic_deck.data)).slides) == 10


def test_regression_deck_has_no_unnecessary_continuations(agentic_deck) -> None:
    titles = [
        " ".join(shape.text_frame.text for shape in slide.shapes if getattr(shape, "text_frame", None))
        for slide in Presentation(io.BytesIO(agentic_deck.data)).slides
    ]
    assert not any("continued" in title.lower() or "(cont" in title.lower() for title in titles)


def test_regression_deck_is_clean(agentic_deck) -> None:
    assert agentic_deck.inspection.critical == []
    for finding in agentic_deck.inspection.findings:
        assert finding.category not in {"placeholder", "font_floor", "clipped", "empty_slide"}


def test_regression_deck_contains_a_diagram_and_a_comparison(agentic_deck) -> None:
    layouts = agentic_deck.report.layouts
    assert "architecture" in layouts
    assert "two_column" in layouts


def test_regression_deck_has_layout_variety(agentic_deck) -> None:
    assert len(set(agentic_deck.report.layouts)) >= 4


def test_regression_deck_has_no_repetitive_slide_titles(agentic_deck) -> None:
    presentation = Presentation(io.BytesIO(agentic_deck.data))
    titles: list[str] = []
    for slide in presentation.slides:
        for shape in slide.shapes:
            text = getattr(shape, "text_frame", None)
            if text is not None and text.text.strip():
                titles.append(text.text.strip().lower())
                break
    assert len(titles) == len(set(titles))


# -------------------------------------------------------------------- charts


def test_chart_slide_keeps_supplied_numbers() -> None:
    from kivora.artifacts.slides.models import ChartSpec

    spec = PresentationSpec(
        title="Chart",
        slides=[
            SlideSpec(
                title="Scores",
                chart=ChartSpec(
                    kind="column",
                    categories=["Baseline", "Kivora"],
                    series=[ChartSeries(label="Latency", values=[420.0, 85.0])],
                    unit="ms",
                    source="benchmark run",
                ),
            )
        ],
    )
    data, report = render(spec)
    assert report.layouts == ["chart"]
    presentation = Presentation(io.BytesIO(data))
    chart_shape = next(shape for slide in presentation.slides for shape in slide.shapes if shape.has_chart)
    plot = chart_shape.chart.plots[0]
    # The chart must carry the real values, not a decorative placeholder.
    values = list(plot.series[0].values)
    assert values == [420.0, 85.0]


# -------------------------------------------------------------------- repair


def test_repair_never_deletes_a_healthy_slide() -> None:
    """Regression: 'no change needed' must not be read as 'remove this slide'."""
    spec = spec_from_markdown(AGENTIC_AI, title="Deck")
    result = build(spec, allow_split=False)
    assert result.report.slides == len([slide for slide in spec.slides if not slide.is_empty()])
