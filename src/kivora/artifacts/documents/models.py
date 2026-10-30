"""Data models for professional document generation."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from kivora.artifacts.types import Block

DocumentType = Literal[
    "report",
    "research_paper",
    "assignment",
    "technical_doc",
    "essay",
    "general",
]

CitationStyle = Literal["apa", "ieee", "mla", "harvard", "none"]

CoverPageStyle = Literal["academic", "executive", "minimal", "none"]


class SectionPlan(BaseModel):
    title: str
    level: int = 1
    description: str = ""
    target_words: int = 250
    content_types: list[str] = Field(default_factory=lambda: ["paragraph"])


class DocumentPlan(BaseModel):
    doc_type: DocumentType = "report"
    title: str = "Untitled Document"
    subtitle: str = ""
    audience: str = "General academic / technical"
    purpose: str = ""
    tone: str = "professional"
    target_word_count: int = 1500
    citation_style: CitationStyle = "none"
    cover_style: CoverPageStyle = "academic"
    include_toc: bool = True
    sections: list[SectionPlan] = Field(default_factory=list)
    source_constraints: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentSpec(BaseModel):
    title: str = "Untitled Document"
    subtitle: str = ""
    doc_type: DocumentType = "general"
    citation_style: CitationStyle = "none"
    cover_style: CoverPageStyle = "academic"
    include_toc: bool = False
    theme: str = "modern"
    author: str = ""
    institution: str = ""
    department: str = ""
    course: str = ""
    date: str = ""
    student_id: str = ""
    supervisor: str = ""
    group_members: list[str] = Field(default_factory=list)
    target_words: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    blocks: list[Block] = Field(default_factory=list)
