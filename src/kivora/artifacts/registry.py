from __future__ import annotations

from kivora.artifacts.adapters.code import (
    JavaScriptAdapter,
    PythonAdapter,
    SqlAdapter,
    TypeScriptAdapter,
)
from kivora.artifacts.adapters.csv import CsvAdapter
from kivora.artifacts.adapters.docx import DocxAdapter
from kivora.artifacts.adapters.html import HtmlAdapter
from kivora.artifacts.adapters.ipynb import IpynbAdapter
from kivora.artifacts.adapters.json import JsonAdapter
from kivora.artifacts.adapters.markdown import MarkdownAdapter
from kivora.artifacts.adapters.pdf import PdfAdapter
from kivora.artifacts.adapters.pptx import PptxAdapter
from kivora.artifacts.adapters.svg import MermaidAdapter, SvgAdapter
from kivora.artifacts.adapters.xlsx import XlsxAdapter
from kivora.artifacts.adapters.zip import ZipAdapter
from kivora.artifacts.types import (
    FORMAT_SPECS,
    ArtifactAdapter,
    FormatSpec,
    UnsupportedFormatError,
)


class ArtifactRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, ArtifactAdapter] = {}

    def register(self, adapter: ArtifactAdapter) -> None:
        self._adapters[adapter.format] = adapter

    def get(self, format_name: str) -> ArtifactAdapter:
        try:
            return self._adapters[format_name]
        except KeyError as exc:
            raise UnsupportedFormatError(format_name) from exc

    def formats(self) -> list[str]:
        return sorted(self._adapters)

    def specs(self) -> list[FormatSpec]:
        return [
            FORMAT_SPECS[name]
            for name in self.formats()
            if name in FORMAT_SPECS
        ]


def default_registry() -> ArtifactRegistry:
    registry = ArtifactRegistry()
    for adapter in (
        MarkdownAdapter(),
        HtmlAdapter(),
        JsonAdapter(),
        CsvAdapter(),
        DocxAdapter(),
        PdfAdapter(),
        PptxAdapter(),
        XlsxAdapter(),
        IpynbAdapter(),
        PythonAdapter(),
        JavaScriptAdapter(),
        TypeScriptAdapter(),
        SqlAdapter(),
        ZipAdapter(),
        MermaidAdapter(),
        SvgAdapter(),
    ):
        registry.register(adapter)
    return registry
