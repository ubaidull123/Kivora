"""Curated first-party skill definitions for the Kivora Agent (Spec §6).

Contains the 8 standard academic and technical skills:
- course-tutor
- flashcards
- quiz-builder
- academic-report
- data-analysis
- presentation
- coding-project
- research
"""

from __future__ import annotations

from kivora.agent.skills.models import SkillManifest

COURSE_TUTOR = SkillManifest(
    id="course-tutor",
    version="1.0.0",
    name="Course Grounded Tutor",
    description="Explain course concepts, lecture materials, and problem sets with verifiable source citations and knowledge checks.",
    when_to_use="When the user asks for explanations, tutoring, conceptual clarification, or study help grounded in their enrolled courses and notes.",
    required_tools=["workspace_overview", "search_knowledge", "get_note", "get_assignment"],
    read_scopes=["/workspace/notes", "/workspace/assignments", "/workspace/attachments"],
    write_scopes=[],
    dependencies=[],
    steps=[
        "Inspect course context, syllabus, or lecture notes using search_knowledge.",
        "Synthesize an intuitive, accurate conceptual explanation.",
        "Cite specific page numbers or lecture sections where the fact originated.",
        "Provide a concise knowledge check question to verify comprehension.",
    ],
    validation=[
        "Every factual claim from course materials includes an exact reference citation.",
        "Explanations match the terminology and definitions taught in the course.",
        "No made-up assumptions or generic filler.",
    ],
    limits={"max_retrieval_chunks": 6},
    output_types=["text", "markdown"],
    instructions="""# Course Tutor Workflow
1. Start by retrieving the relevant course context using `search_knowledge` or `get_note`.
2. Anchor explanations in the user's lecture notes and textbook excerpts.
3. Use KaTeX for mathematical expressions ($...$ inline or $$...$$ display).
4. Provide concrete examples and close with a brief question to test understanding.
""",
)

FLASHCARDS = SkillManifest(
    id="flashcards",
    version="1.0.0",
    name="Atomized Flashcard Generator",
    description="Extract atomized, source-grounded question/answer pairs from lecture notes and readings for spaced repetition.",
    when_to_use="When the user wants flashcards, memory aids, or review decks from an assignment or note.",
    required_tools=["search_knowledge", "get_note", "generate_flashcards"],
    read_scopes=["/workspace/notes", "/workspace/attachments"],
    write_scopes=["/workspace/artifacts"],
    dependencies=[],
    steps=[
        "Read source note or document chunks via search_knowledge.",
        "Identify core facts, formulas, definitions, and relationships.",
        "Atomize into single-concept question/answer pairs (avoid compound cards).",
        "Create a structured, interactive flashcard deck with the generate_flashcards tool.",
    ],
    validation=[
        "Each card tests exactly one atomized concept.",
        "Answers are unambiguous, concise, and cite the source page or section.",
        "No cards test trivial or obvious trivia.",
    ],
    limits={"card_count": 20},
    output_types=["md", "json"],
    instructions="""# Flashcard Generation Workflow
1. Inspect the source document and identify essential testing targets.
2. For each concept, form a clear prompt on the front and a crisp, verifiable answer on the back.
3. Include the source reference (e.g. `[Lecture 3, p. 4]`) with each answer.
4. Call `generate_flashcards` to create the interactive deck in chat.
""",
)

QUIZ_BUILDER = SkillManifest(
    id="quiz-builder",
    version="1.0.0",
    name="Source-Grounded Quiz Builder",
    description="Build comprehensive practice quizzes with difficulty distribution, answer keys, explanations, and citations.",
    when_to_use="When the user requests a practice exam, quiz, multiple-choice questions, or diagnostic test from course materials.",
    required_tools=["search_knowledge", "get_note", "get_assignment", "generate_quiz"],
    read_scopes=["/workspace/notes", "/workspace/assignments", "/workspace/attachments"],
    write_scopes=["/workspace/artifacts"],
    dependencies=[],
    steps=[
        "Survey assignment objectives, rubric criteria, or notes.",
        "Construct questions spanning recall, application, and analysis levels.",
        "Provide 4 distinct choices per question with plausible, substantive distractors.",
        "Ensure all 4 choices share balanced length, parallel grammar, and equal detail (do not give away the answer by making it longer).",
        "Include an answer key with detailed step-by-step rationale and citations.",
    ],
    validation=[
        "Questions are accurately grounded in course materials.",
        "Only one choice is correct; distractors represent common misconceptions of comparable length.",
        "No option length bias: the correct answer is not noticeably longer or more detailed than distractors.",
        "Every explanation cites the source chunk.",
    ],
    limits={"min_questions": 10},
    output_types=["md", "html", "pdf"],
    instructions="""# Quiz Builder Workflow
1. Check course objectives and assignments using `workspace_overview` and `search_knowledge`.
2. Use the requested question count, never fewer than 10.
3. Give every question a concise topic label, four choices, one correct answer, a teaching explanation, and a source reference.
4. CRITICAL OPTION PARITY: Every choice in a question must have comparable word count (within ±25%) and equal detail. Never make the correct answer longer, more nuanced, or more qualified than the distractors.
5. Call `generate_quiz` so the student can take the quiz interactively in chat.
""",
)

ACADEMIC_REPORT = SkillManifest(
    id="academic-report",
    version="1.0.0",
    name="Academic Report & Essay Studio",
    description="Produce formal academic papers, lab reports, and essays conforming to rubrics, with section hierarchy and formatting.",
    when_to_use="When the user wants to write, draft, or polish an academic paper, lab report, essay, or case study for an assignment.",
    required_tools=["workspace_overview", "search_knowledge", "get_assignment", "create_artifact", "inspect_artifact"],
    read_scopes=["/workspace/notes", "/workspace/assignments", "/workspace/attachments"],
    write_scopes=["/workspace/artifacts"],
    dependencies=["docx", "reportlab", "pypdf"],
    steps=[
        "Extract rubric and assignment instructions using get_assignment.",
        "Gather empirical evidence and citations from notes and attachments.",
        "Draft structured sections: Abstract, Introduction, Methodology, Results, Discussion, References.",
        "Render the complete document in DOCX or PDF format.",
        "Validate formatting, structure, and font legibility.",
    ],
    validation=[
        "All rubric criteria are directly addressed in designated sections.",
        "Full document is generated (no incomplete placeholders or 'TODO' snippets).",
        "Includes real citations and formal mathematical or tabular data where relevant.",
    ],
    limits={"max_pages": 15},
    output_types=["docx", "pdf", "md"],
    instructions="""# Academic Report Workflow
1. Read the assignment description, checklist, and rubric.
2. Outline all required sections.
3. Write complete, scholarly prose with standard academic headings (`#`, `##`, `###`).
4. Generate the deliverable using `create_artifact` and check its validation status.
""",
)

DATA_ANALYSIS = SkillManifest(
    id="data-analysis",
    version="1.0.0",
    name="Reproducible Data Analysis",
    description="Analyze datasets (CSV, XLSX), perform statistical validation, and build clean Jupyter notebooks and spreadsheets.",
    when_to_use="When the task involves tabular datasets, statistical calculations, regressions, data cleaning, or spreadsheet modeling.",
    required_tools=["read_file", "write_file", "create_artifact", "inspect_artifact"],
    read_scopes=["/workspace/attachments", "/external", "/scratch"],
    write_scopes=["/scratch", "/workspace/artifacts"],
    dependencies=["pandas", "openpyxl"],
    steps=[
        "Inspect data schema, row counts, and summary statistics.",
        "Formulate analysis plan and statistical tests.",
        "Write reproducible Python analysis code or spreadsheet formulas.",
        "Validate numerical results and verify calculation consistency.",
        "Produce documented notebook (.ipynb) or formatted workbook (.xlsx).",
    ],
    validation=[
        "All formulas in spreadsheets use valid standard uppercase syntax (SUM, AVERAGE).",
        "Notebook cells follow logical dataflow: imports -> load -> clean -> compute -> plot.",
        "No hardcoded synthetic numbers presented as real calculations.",
    ],
    limits={"max_rows_preview": 500},
    output_types=["xlsx", "ipynb", "csv"],
    instructions="""# Data Analysis Workflow
1. Read file headers and sample rows via `read_file`.
2. Perform computations with verifiable formulas or notebook cells.
3. Deliver the workbook or notebook artifact with clear explanatory text and summary statistics.
""",
)

PRESENTATION = SkillManifest(
    id="presentation",
    version="1.0.0",
    name="Slide Presentation Studio",
    description="Design structured, highly legible presentations with slide layouts, consistent themes, and concise speaker notes.",
    when_to_use="When the user wants to create a slide deck, presentation, pitch, or lecture slides (.pptx).",
    required_tools=["search_knowledge", "get_assignment", "create_artifact", "inspect_artifact"],
    read_scopes=["/workspace/notes", "/workspace/assignments"],
    write_scopes=["/workspace/artifacts"],
    dependencies=["python-pptx"],
    steps=[
        "Determine audience, slide count target, and key takeaway.",
        "Structure outline: title, problem, analysis, solution, conclusion.",
        "Select appropriate slide layout per slide (title, split bullet, metric card).",
        "Generate PPTX artifact with balanced text density and clear font floors.",
    ],
    validation=[
        "Slide text is concise (maximum 5-6 bullets per slide, no walls of text).",
        "Consistent styling across slides.",
        "No slide overflow or clipped content.",
    ],
    limits={"slide_count": 12},
    output_types=["pptx"],
    instructions="""# Presentation Studio Workflow
1. Determine the presentation structure and slide sequence.
2. For each slide, write a clear `## Slide Title` followed by punchy bullet points and callouts.
3. Use `create_artifact` with format='pptx' and verify the output.
""",
)

CODING_PROJECT = SkillManifest(
    id="coding-project",
    version="1.0.0",
    name="Coding Project Assistant",
    description="Inspect repositories, plan targeted code changes, edit files safely, run tests, and summarize diffs.",
    when_to_use="When the task involves software development, bug fixing, refactoring, or script authoring in a code workspace.",
    required_tools=["list_files", "read_file", "write_file", "edit_file", "diff_file", "move_file"],
    read_scopes=["/scratch", "/external"],
    write_scopes=["/scratch", "/external"],
    dependencies=[],
    steps=[
        "Map project directory and find entry points via list_files and read_file.",
        "Draft minimal, reversible change plan.",
        "Review proposed changes with diff_file before applying.",
        "Apply edits with edit_file or write_file.",
        "Verify changes and summarize diffs.",
    ],
    validation=[
        "Minimal diffs that preserve surrounding formatting and comments.",
        "No unauthorized modification to files outside granted boundaries.",
        "No broken imports or syntax errors.",
    ],
    limits={"max_file_edits": 10},
    output_types=["code", "diff"],
    instructions="""# Coding Project Workflow
1. Explore existing files and tests before making modifications.
2. Use `diff_file` to verify proposed edits.
3. Apply targeted changes with `edit_file` rather than rewriting entire files.
4. Verify results and report clean diff summaries.
""",
)

RESEARCH = SkillManifest(
    id="research",
    version="1.0.0",
    name="Source-Ledger Research",
    description="Conduct systematic source synthesis, cross-referencing multiple documents and tracking verifiable citations.",
    when_to_use="When synthesizing across multiple documents, papers, or literature reviews.",
    required_tools=["workspace_overview", "search_knowledge", "read_file", "save_memory"],
    read_scopes=["/workspace/attachments", "/workspace/notes"],
    write_scopes=["/scratch"],
    dependencies=[],
    steps=[
        "Identify key research questions and search terms.",
        "Query knowledge base across attachments and notes.",
        "Cross-reference competing or corroborating findings.",
        "Produce evidence ledger mapping each claim to exact chunk citations.",
    ],
    validation=[
        "Every claim in the synthesis maps to at least one verified source chunk.",
        "Directly distinguishes source facts from agent inferences.",
        "Conflicting findings in sources are highlighted rather than ignored.",
    ],
    limits={"max_sources": 10},
    output_types=["md", "text"],
    instructions="""# Research Synthesis Workflow
1. Formulate search queries to find all relevant source documents.
2. Extract exact quotes and chunk references.
3. Build a structured synthesis table with Columns: Topic, Finding, Source, Page/Ref.
4. Save key persistent facts to durable memory using `save_memory`.
""",
)

FIRST_PARTY_SKILLS: dict[str, SkillManifest] = {
    COURSE_TUTOR.id: COURSE_TUTOR,
    FLASHCARDS.id: FLASHCARDS,
    QUIZ_BUILDER.id: QUIZ_BUILDER,
    ACADEMIC_REPORT.id: ACADEMIC_REPORT,
    DATA_ANALYSIS.id: DATA_ANALYSIS,
    PRESENTATION.id: PRESENTATION,
    CODING_PROJECT.id: CODING_PROJECT,
    RESEARCH.id: RESEARCH,
}
