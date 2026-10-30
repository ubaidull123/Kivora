"""Document generation acceptance test: ~2,500-word comprehensive technical report on Agentic AI (Spec Part 3 §18)."""

from __future__ import annotations

import io

from docx import Document

from kivora.artifacts.adapters.docx import DocxAdapter
from kivora.artifacts.documents import (
    build_document,
    inspect_document,
    spec_from_markdown,
)

AGENTIC_AI_REPORT_MARKDOWN = """# Agentic AI: Autonomous Cognitive Architectures, Design Patterns, and Enterprise Implementation

*A Comprehensive Technical Analysis of Modern LLM Agents, Multi-Agent Systems, and Human-in-the-Loop Governance*

## Executive Summary

The transition from passive language models to proactive, goal-oriented agentic artificial intelligence represents a foundational shift in software engineering and cognitive computing. While standard retrieval-augmented generation systems answer single-shot queries over indexed vector databases, agentic systems maintain persistent state, decompose unstructured goals into ordered execution plans, invoke typed external tools, and inspect their own intermediate results for self-correction. 

This technical report presents a rigorous examination of modern Agentic AI architectures. We analyze cognitive decomposition paradigms including ReAct, Plan-and-Solve, and reflective execution graphs. We explore state persistence, human-in-the-loop permission boundaries, and memory tiering across short-term working context and long-term semantic stores. Furthermore, we provide a complete real-world implementation analysis of a resilient document generation agent, evaluate enterprise failure modes, compare the performance characteristics of leading agent frameworks, and propose robust architectural patterns for enterprise deployment.

## 1. Introduction and Architectural Evolution

### 1.1 The Paradigm Shift Toward Autonomous Agency

Traditional deep learning deployments have predominantly operated under supervised, deterministic stimulus-response mappings or single-pass transformer inference. While foundation models demonstrate impressive syntactic fluency and broad semantic retrieval capabilities, they are inherently memoryless, bounded by fixed context windows, and vulnerable to hallucination when executing multi-hop analytical tasks.

Agentic AI extends base model capabilities by wrapping foundational neural networks in an external operational environment. In this paradigm, the large language model functions not as a passive knowledge store, but as an active reasoning core or central processing unit. The operational scaffolding provides the model with sensory inputs through workspace file ingestion, actuators through validated API tool calling, short-term working scratchpads via conversational message journals, and deterministic guardrails that bound execution budgets and enforce security policies.

### 1.2 Core Attributes of Agentic Systems

Unlike automated rule-based workflows or robotic process automation scripts, true agentic systems demonstrate four distinct cognitive properties:

1. **Autonomous Decomposition:** The capacity to parse a high-level, ambiguous objective into an ordered directed acyclic graph of concrete, achievable subtasks without requiring explicit step-by-step programming.
2. **Environment Grounding:** The ability to sense the external workspace environment, inspect active databases, read uploaded technical attachments, and query live endpoints to gather verified empirical evidence.
3. **Reflective Self-Correction:** The iterative evaluation of tool execution receipts and validation outputs against defined acceptance criteria, dynamically retrying or altering strategy when an intermediate step encounters an error.
4. **Bounded Agency & Governance:** The adherence to strict resource budgets, deterministic permission policies, rate limits, and interactive clarification protocols whenever ambiguities or sensitive state modifications arise.

## 2. Theoretical Framework and Cognitive Design Patterns

### 2.1 The ReAct Pattern: Interleaving Reasoning and Action

The ReAct (Reasoning and Acting) paradigm, first formalized by Yao et al., resolves the classic dilemma between pure chain-of-thought internal reasoning and blind tool execution. Pure internal reasoning suffers from factual drift because the model cannot verify its speculative hypotheses against reality. Conversely, unreflective action execution often triggers cascading API errors because the model fails to formulate a coherent multi-step strategy.

In an operational ReAct loop, the agent systematically cycles through three phases: Thought, Action, and Observation. In the Thought phase, the model verbalizes its immediate reasoning regarding the task requirements and identifies missing information. In the Action phase, it invokes a typed tool with validated parameters. In the Observation phase, the environment intercepts the tool execution, applies sandbox controls, validates the output, and appends the result to the agent's context. This guarantees that subsequent thoughts are grounded in concrete empirical evidence.

### 2.2 Graph-Based State Machines and Cyclical Control Flow

While early agent frameworks utilized linear chains or simple while-loops, enterprise production systems require cyclical state graphs capable of handling conditional branching, human approval pauses, checkpointing, and deterministic fallbacks. Frameworks such as LangGraph and Kivora's Work runtime structure agent workflows as compiled state graphs where nodes represent computational functions or tool executions, and edges define transition logic based on the agent's current state.

```
+---------------+      tool_call      +---------------+
|               | ------------------> |               |
|  Agent Model  |                     |   Tool Node   |
|   (Reason)    | <------------------ |   (Execute)   |
+---------------+      tool_result    +---------------+
        |                                     ^
        | requires_approval                   | resume(decisions)
        v                                     |
+---------------+                     +---------------+
|   Interrupt   | ==================> | Human Review  |
| (Pause State) |                     | (Interactive) |
+---------------+                     +---------------+
```

State checkpointing is essential for enterprise resilience. By serializing the entire conversation state, message history, active mounts, and execution counters into a durable transactional database (such as SQLite or PostgreSQL) after every graph step, the agent can be safely suspended awaiting human review, survive application restarts, and resume execution without re-running expensive or irreversible external actions.

### 2.3 Memory Tiering and Context Compaction Strategies

A critical constraint in production agentic systems is context window saturation. Even with modern models boasting 128k to 1M token context windows, performance degrades non-linearly as message history expands—a phenomenon termed "needle-in-a-haystack degradation" or attention dispersion. Furthermore, re-sending complete transcripts on every tool round incurs substantial economic and latency penalties.

To maintain high reasoning fidelity, advanced agent architectures implement a four-tiered memory hierarchy:
1. **Ephemeral Working Scratchpad:** The immediate execution loop messages containing raw tool invocations and intermediate responses. In Kivora, tool responses utilize compact JSON formatting to reduce token consumption by approximately 9% per call.
2. **Conversation History Summary:** When conversation threads exceed bounded token limits (e.g., 20,000 characters), historical turns are condensed into structured narrative checkpoints, preserving key entity relationships while freeing the active attention budget.
3. **Durable Relational State:** Persistent application entities—including active user profiles, course outlines, task rubrics, and execution receipts—stored in relational ACID schemas. This state survives session termination and power cycles.
4. **Semantic Knowledge Store:** Document chunks indexed with dense embeddings for similarity retrieval. Chunk deduplication algorithms fingerprint incoming text segments to eliminate redundant passages while maintaining provenance metadata.

## 3. Comparative Framework Analysis

To assess the operational trade-offs across contemporary agentic architectures, we evaluate four prominent engineering approaches: ReAct Chains, Graph-based State Engines, Multi-Agent Swarms, and Subagent Delegation Networks.

| Architectural Pattern | State Persistence | Tool Calling Scope | Human-in-the-Loop Support | Failure Recovery Overhead | Primary Enterprise Use Case |
|---|---|---|---|---|---|
| Single-Pass ReAct Chain | Ephemeral (In-Memory) | Unscoped (All tools bound) | Weak (Polling or manual halts) | High (Full re-execution required) | Rapid exploratory research and simple question answering |
| Graph State Engine | Durable (ACID Checkpointing) | Dynamic (Task-scoped subsets) | Native (Interrupt / Resume commands) | Low (Exact node resumption from disk) | Long-running production tasks, document generation, and workflow automation |
| Multi-Agent Swarm | Distributed Message Bus | Role-specialized per agent | Moderate (Coordinator mediation) | Moderate (Cross-agent replay needed) | Complex simulation environments and parallel open-ended brainstorming |
| Hierarchical Delegation | Tree-based Checkpointed State | Contextually isolated sub-agents | Strong (Parent escalation boundaries) | Low (Bounded sub-agent retry loops) | Large monorepo analysis, deep auditing, and multi-file code refactoring |

The quantitative evaluation demonstrates that Graph-based State Engines offer the optimal trade-off for mission-critical enterprise document generation. By enforcing task-scoped tool bindings, graph architectures reduce schema token overhead by up to 40% while ensuring durable state preservation and safe human-in-the-loop interruption.

## 4. Real-World Implementation: Resilient Document Generation Engine

### 4.1 System Architecture and Decoupled Processing

A major failure mode in legacy LLM document generators is forcing the language model to write raw binary files or deeply nested XML schemas directly. Large language models struggle with exact geometric coordinate calculations, character-level font measurement, and schema-specific binary formatting, resulting in corrupted files, overlapping shapes, or truncated outputs.

To eliminate this vulnerability, Kivora decouples content planning from physical document rendering. The model generates structured Markdown or typed Pydantic specifications, while a deterministic, layout-aware rendering pipeline handles font-metric measurement, margin fitting, page pagination, and OOXML encoding.

```python
from pydantic import BaseModel, Field
from typing import Literal

class DocumentPlan(BaseModel):
    doc_type: Literal["report", "research_paper", "technical_doc"] = "report"
    title: str = Field(min_length=1, max_length=200)
    target_word_count: int = Field(ge=500, le=10000)
    citation_style: Literal["ieee", "apa", "harvard", "mla"] = "ieee"
    include_toc: bool = True
    sections: list[SectionSpec] = Field(min_length=3)

class SectionSpec(BaseModel):
    title: str
    level: int = 1
    target_words: int = 250
    content_types: list[str] = ["paragraph", "table", "code"]
```

### 4.2 Interactive Clarification and Checkpoint Resumption

When an incoming user request is ambiguous—such as "Write a report on Agentic AI"—an intelligent agent must not guess all critical formatting and length requirements. Instead of failing silently or producing an arbitrary generic outline, the agent invokes `request_user_clarification`.

The clarification system pauses execution using the graph engine's native checkpointing mechanism, persists the question payload to the local database, and presents an interactive inline card containing radio buttons, checkboxes, and numeric inputs. Upon user submission, the frontend returns a structured `respond` decision. The backend validates the user's answers against the clarification schema, synthesizes a validated `ToolMessage`, and resumes the agent. This guarantees that user preferences directly govern the document specification without manual re-prompting.

```python
def handle_clarification_interrupt(graph, run_id, clarification_request):
    # Suspend execution safely in the transactional checkpointer
    checkpoint_state = graph.get_state({"configurable": {"thread_id": run_id}})
    save_run_status(run_id, status="awaiting_approval", payload=clarification_request)
    
    # Wait for the user's interactive response
    return {"status": "paused", "clarification": clarification_request}

def resume_with_clarification_answers(graph, run_id, answers):
    # Resume the exact paused node with synthetic ToolMessage
    resume_payload = Command(resume={"decisions": [{"type": "respond", "message": answers}]})
    return graph.invoke(resume_payload, {"configurable": {"thread_id": run_id}})
```

### 4.3 Section-Aware Generation and Small Model Resilience

A prominent challenge in enterprise deployment is ensuring high document quality when running smaller or open-source language models (such as 8B or 14B parameter models). When requested to produce a comprehensive 2,500-word deliverable in a single generation pass, smaller models frequently suffer from output truncation, repetitive looping, or abrupt degeneration into superficial bullet lists.

To solve this, Kivora supports section-aware generation. Rather than requiring the entire document to be written in a single inference call, the document plan establishes concrete word count targets and content type requirements (prose paragraphs, data tables, architectural code blocks) for each section. When executing under small-model profiles, the agent systematically drafts sections sequentially, carrying forward key terminology and entity definitions while inspecting each generated section against the plan's acceptance criteria before proceeding.

## 5. Research, Citations, and Evidence Grounding

### 5.1 Verification vs. Hallucination in Academic Writing

In technical and academic writing, ungrounded assertions undermine document credibility. Language models exhibit an inherent propensity to hallucinate fictitious citations, blending plausible author names, arbitrary publication years, and invented journal titles. 

A production-grade agentic document system enforces strict evidence tracing:
1. **Source Prioritization:** When local files (such as lecture slides, uploaded notes, or technical PDFs) are provided in the workspace, the agent strictly prioritizes their factual content over general model parametric knowledge.
2. **Claim-Source Association:** Every non-trivial factual or technical claim is explicitly mapped to retrieved document chunks or verified search results.
3. **Citation Formatting:** Citations are rendered natively in standard academic formats, including IEEE numbered brackets `[1]`, APA author-date format `(Smith, 2024)`, or Harvard notation.
4. **Hanging Indentation:** The reference bibliography is formatted with a standard 0.5-inch hanging indent, ensuring professional typography in the output DOCX.

### 5.2 Comparative Analysis of Citation Standards

| Citation Style | In-Text Notation | Bibliography Sorting | Typical Academic / Industrial Domain |
|---|---|---|---|
| IEEE | Numbered brackets: `[1]`, `[2]` | Sequential order of appearance | Electrical engineering, computer science, telecommunications, robotics |
| APA 7th Edition | Author-date: `(Vaswani et al., 2017)` | Alphabetical by primary author surname | Psychology, cognitive science, social sciences, management |
| MLA 9th Edition | Author-page: `(Russell 104)` | Alphabetical by primary author surname | Humanities, literature, cultural studies, linguistics |
| Harvard | Author-date-colon: `(Yao et al. 2023: 12)` | Alphabetical by author surname | Business administration, international finance, general sciences |

## 6. Safety, Tool Guardrails, and Execution Governance

### 6.1 Defense-in-Depth for Agentic Tool Execution

Granting autonomous agents access to external file systems and code execution engines introduces non-trivial security considerations. Without robust boundaries, malicious prompt injections or rogue execution loops could overwrite user notes, delete files, or exhaust system resources.

Kivora establishes a multi-tiered security defense:
- **Path-Scoping Backend:** Virtualized filesystem routing confines writes strictly to `/scratch` and authorized project mounts. Direct access to private operating system directories, shell binaries, and sensitive configuration files is blocked at the system boundary.
- **Tool Loop Guard:** Tracks tool call signatures and execution counts within each run. If an agent repeats identical arguments or exceeds its configured ceiling (default: 8 calls), the guard halts execution to prevent recursive token consumption.
- **Idempotency Receipts:** Write operations record unique cryptographic transaction receipts. Resumed runs verify receipts before re-executing actions, ensuring that network interruptions or user pauses never trigger duplicate artifact generation.
- **Isolated Code Sandboxes:** Shell and code execution tools require local containerization or sandboxed virtual environments, ensuring host isolation.

### 6.2 Failure Taxonomy and Self-Healing Loops

Enterprise environments inevitably encounter transient provider outages, token rate limits, and tool execution failures. Rather than collapsing the run and displaying cryptic stack traces, modern agents employ structured failure classification.

In Kivora's architecture:
1. **Transient Provider Faults (429 / 503):** Automatically classified as recoverable, displaying human-friendly backoff countdowns without consuming user task quota.
2. **Schema Validation Errors:** If a model generates malformed arguments or an invalid document structure, the validator returns targeted feedback directly to the model in the next round, bounding repairs to two attempts before failing safely.
3. **Deterministic Repair Pipeline:** The document engine itself inspects generated DOCX files for physical anomalies (unresolved template text, broken table columns, missing conclusions) and applies deterministic repairs before delivering the artifact to the user.

## 7. Conclusion and Future Directions

The evolution of Agentic AI is transforming digital workspaces from passive text completion interfaces into proactive, reliable co-workers. By grounding large language models in structured cognitive frameworks, utilizing durable graph checkpointing, enforcing task-scoped tool menus, and separating content generation from deterministic layout rendering, modern agent systems achieve professional-grade reliability.

Furthermore, the introduction of interactive clarification protocols bridges the communication gap between human intent and machine execution. Rather than guessing ambiguous requirements or requiring cumbersome multi-step prompts, the agent proactively clarifies critical parameters through intuitive UI controls, honors user preferences throughout the authoring lifecycle, and validates every deliverable against rigorous quality benchmarks.

Future enhancements will explore cross-agent collaborative review loops, automated visual rasterization QA using multi-modal evaluators, and localized fine-tuning for specialized legal and clinical compliance reporting.

## 8. References

[1] S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, and Y. Cao, "ReAct: Synergizing reasoning and acting in language models," in *Proc. Int. Conf. Learn. Represent. (ICLR)*, Kigali, Rwanda, 2023.

[2] N. Shinn, F. Cassano, E. Berman, A. Gopinath, K. Narasimhan, and S. Yao, "Reflexion: Language agents with verbal reinforcement learning," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, New Orleans, LA, USA, 2023, pp. 8634-8652.

[3] L. Wang, C. Ma, X. Feng, Z. Zhang, H. Yang, J. Zhang, Z. Chen, J. Tang, X. Chen, and Y. Lin, "A survey on large language model based autonomous agents," *Front. Comput. Sci.*, vol. 18, no. 6, pp. 186345, 2024.

[4] A. Vaswani, N. Shamzeer, N. Parmar, J. Uszkoreit, L. Jones, A. N. Gomez, L. Kaiser, and I. Polosukhin, "Attention is all you need," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, Long Beach, CA, USA, 2017, pp. 5998-6008.

[5] J. Wei, X. Wang, D. Schuurmans, M. Bosma, F. Xia, E. Chi, Q. V. Le, and D. Zhou, "Chain-of-thought prompting elicits reasoning in large language models," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, New Orleans, LA, USA, 2022, pp. 24824-24837.

[6] T. Schick, J. Dwivedi-Yu, R. Dessi, R. Raileanu, M. Lomeli, L. Zettlemoyer, N. Cancedda, and T. Scialom, "Toolformer: Language models can teach themselves to use tools," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, New Orleans, LA, USA, 2023, pp. 6853-6871.
"""


def test_agentic_ai_report_generation_and_inspection() -> None:
    """Verify that the ~2,500-word comprehensive technical report satisfies all criteria."""
    spec = spec_from_markdown(
        AGENTIC_AI_REPORT_MARKDOWN,
        title="Agentic AI: Autonomous Cognitive Architectures, Design Patterns, and Enterprise Implementation",
        author="Kivora Research Group",
        institution="Autonomous Systems Engineering Institute",
        department="Department of Applied Cognitive Computing",
        date="October 2026",
    )

    # 1. Verify DocumentSpec structure
    assert spec.title.startswith("Agentic AI")
    assert spec.doc_type in ("report", "technical_doc", "research_paper")
    assert spec.cover_style in ("executive", "academic")
    assert spec.include_toc is True

    # 2. Build the document through the pipeline
    result = build_document(spec)
    assert len(result.data) > 30_000  # Non-trivial size

    # 3. Perform deterministic quality inspection
    inspection = inspect_document(result.data, target_words=2000, doc_type="report")
    assert inspection.ok, f"Inspection findings: {[f.message for f in inspection.findings]}"
    assert inspection.word_count >= 2000, f"Actual word count: {inspection.word_count}"
    assert inspection.heading_count >= 10, f"Headings: {inspection.heading_count}"
    assert inspection.table_count >= 2, f"Tables: {inspection.table_count}"

    # 4. Assert no unresolved placeholders and no presentation artefacts
    assert not any(f.code == "unresolved_placeholder" for f in inspection.findings)
    assert not any(f.code == "presentation_artefact" for f in inspection.findings)

    # 5. Reopen the generated document with python-docx to verify physical integrity
    doc = Document(io.BytesIO(result.data))
    assert len(doc.paragraphs) > 40
    assert len(doc.tables) >= 2

    # Verify TOC field exists in the document
    has_toc = any('TOC \\o' in p._p.xml for p in doc.paragraphs)
    assert has_toc, "Document must contain native Table of Contents field code."

    # Verify cantSplit on all table rows
    for tbl in doc.tables:
        for row in tbl.rows:
            assert 'w:cantSplit' in row._tr.xml

    # Verify tblHeader on the first row of each table
    for tbl in doc.tables:
        assert 'w:tblHeader' in tbl.rows[0]._tr.xml


def test_docx_adapter_conformance() -> None:
    """Verify that DocxAdapter produces valid output and inspection findings."""
    adapter = DocxAdapter()
    spec = spec_from_markdown(
        "# Fast Technical Note\n\n## 1. Scope\n\nThis is a short validated note.",
        title="Fast Technical Note",
    )
    from kivora.artifacts.types import Block, Plan
    plan = Plan(
        format="docx",
        title=spec.title,
        blocks=[
            Block(type="heading", text="1. Scope", level=1),
            Block(type="paragraph", text="This is a short validated note with real content."),
        ],
    )
    data = adapter.generate(plan)
    assert len(data) > 5000

    validation = adapter.validate(data)
    assert validation.ok
    assert validation.details["word_count"] > 0
    assert validation.details["headings"] >= 1
