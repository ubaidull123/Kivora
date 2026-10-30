"""Professional document generation engine for Kivora.

Pipeline: spec (models) -> styles / layouts -> render -> deterministic inspection -> repair.
"""

from __future__ import annotations

from kivora.artifacts.documents.builder import (
    detect_citation_style,
    detect_document_type,
    spec_from_markdown,
    spec_from_plan,
)
from kivora.artifacts.documents.inspect import (
    DocumentFinding,
    DocumentInspectionResult,
    inspect_document,
)
from kivora.artifacts.documents.models import (
    CitationStyle,
    CoverPageStyle,
    DocumentPlan,
    DocumentSpec,
    DocumentType,
    SectionPlan,
)
from kivora.artifacts.documents.pipeline import (
    DocumentBuildResult,
    build_document,
    repair_spec,
)
from kivora.artifacts.documents.render import render_document

__all__ = [
    "CitationStyle",
    "CoverPageStyle",
    "DocumentBuildResult",
    "DocumentFinding",
    "DocumentInspectionResult",
    "DocumentPlan",
    "DocumentSpec",
    "DocumentType",
    "SectionPlan",
    "build_document",
    "detect_citation_style",
    "detect_document_type",
    "inspect_document",
    "render_document",
    "repair_spec",
    "spec_from_markdown",
    "spec_from_plan",
]
