# Kivora

<div align="center">

<img src="src/kivora/assets/icon.png" alt="Kivora Logo" width="96" height="96" />

### The Local-First AI Study Copilot

A private, syllabus-grounded academic workspace for students. Organize courses, attach textbooks and lecture slides, and generate verified study deliverables against university grading rubrics.

[![Windows Setup](https://img.shields.io/badge/Windows-Setup_.exe-5547F5?logo=windows&logoColor=white)](https://kivora.ubaidullahsaeed.me)
[![Local First](https://img.shields.io/badge/Storage-100%25_Local_SQLite-D9F65E?labelColor=0C0A1D&color=D9F65E)](https://kivora.ubaidullahsaeed.me)
[![Privacy](https://img.shields.io/badge/Privacy-Encrypted_Keyring-201D38)](https://kivora.ubaidullahsaeed.me)
[![Release](https://img.shields.io/badge/Release-v0.1.0-5547F5)](https://github.com/ubaidull123/Kivora/releases/latest)

[**Visit Official Landing Page**](https://kivora.ubaidullahsaeed.me) · [**Download Windows Installer (.exe)**](https://github.com/ubaidull123/Kivora/releases/latest) · [**Report Issue / Suggestion**](https://github.com/ubaidull123/Kivora/issues)

</div>

---

## What is Kivora?

Generic chatbots hallucinate textbook citations, demand expensive monthly cloud subscriptions, and scrape your private notes to train their models.

**Kivora is different:**
- **100% Local & Private**: All notes, textbooks, slides, and chats live in an SQLite database on your device. Zero external cloud tracking.
- **Course Syllabus Grounding**: Attach reference textbooks, PDFs, and slide decks to each course so the AI answers from your actual materials.
- **Academic Rubric Verification**: Breaks down complex assignment briefs into actionable steps, executes Python analysis in a client-side WASM sandbox, and verifies criteria against your grading rubric.
- **Bring Your Own Model or Run Offline**: Connect your preferred provider (OpenAI, OpenRouter, Groq) or run 100% free and offline using a local Ollama model.
- **Direct Installer Setup**: Packaged as a clean `.exe` Windows installer that auto-configures system PATH with zero manual zip extraction.

---

## App Interface

### Home Dashboard
A clean overview of your courses, upcoming assignment deadlines, and quick file generators.
![Kivora Home Dashboard](assets/screenshots/app_home.png)

### Course Assistant & Multi-Step Reasoning
Ask questions with direct context from your textbooks and lecture slides. Transparent reasoning and tool receipts let you audit every action.
![Kivora Course Assistant](assets/screenshots/app_assistant.png)

### Assignments & Rubric Breakdown
Deconstruct instructor prompts into clear checklists and auto-evaluate submissions against academic criteria.
![Kivora Assignments and Rubrics](assets/screenshots/app_assignments.png)

### First-Run 30-Second Setup
Clean first-run onboarding: pick your workspace, enter your profile name, and connect your model (or skip and set up later).
![Kivora Setup Wizard](assets/screenshots/app_setup.png)

### Help, Updates & Direct Feedback
Check for updates with one click, send suggestions directly to the creator, and read notes from the developer.
![Kivora Help and Support](assets/screenshots/app_help.png)

---

## Installation & Getting Started

### Windows 10 / 11
1. Visit the [**Official Kivora Landing Page**](https://kivora.ubaidullahsaeed.me) or [**GitHub Releases**](https://github.com/ubaidull123/Kivora/releases/latest).
2. Download `Kivora-Setup-0.1.1.exe` (no zip file required).
3. Run the installer. It will automatically install Kivora into your user profile and register `kivora` on your system PATH.
4. Launch Kivora from your Start Menu or terminal:
   ```bash
   kivora
   ```

### macOS & Linux
Install the Kivora CLI with one command:
```bash
curl -fsSL https://kivora.ubaidullahsaeed.me/install.sh | bash
```
Once installed, launch Kivora from any terminal:
```bash
kivora
```

---

## Developer Quick Start

To develop or inspect Kivora locally:

### Prerequisites
- Python 3.11+
- Node.js 20+ & pnpm
- [Astral `uv`](https://docs.astral.sh/uv/)

### Setup & Run
```bash
# 1. Clone repository
git clone https://github.com/ubaidull123/Kivora.git
cd Kivora

# 2. Install backend & frontend dependencies
uv sync --all-extras
pnpm --dir web install

# 3. Build frontend
pnpm --dir web build

# 4. Start Kivora in desktop window mode
uv run python -m kivora
```

To run in headless or browser mode:
```bash
uv run python -m kivora --web
# or
uv run python -m kivora --headless --port 4317
```

---

## Architecture Overview

```
Kivora/
├── src/kivora/             # Core Python backend (FastAPI, SQLite, SQLAlchemy, AI providers)
│   ├── ai/                 # Multi-provider LLM integrations (OpenAI, OpenRouter, Groq, Ollama)
│   ├── api/                # REST endpoints and Server-Sent Event streaming routes
│   ├── core/               # Application context, encrypted OS keyring secrets, paths
│   ├── desktop.py          # Native pywebview desktop window shell
│   └── services/           # Academic business logic (courses, notes, rubrics, work plans)
├── web/                    # React 19 single-page app (Tailwind CSS, Vite, Radix UI)
├── landing/                # Dedicated landing page website deployed to Vercel
├── installer/              # Inno Setup Windows installer configuration (kivora.iss)
└── tests/                  # End-to-end Playwright tests, accessibility (axe-core), and unit tests
```

---

## Support & Suggestions

Found an issue or have a suggestion? Use the in-app **Help & Support** tab or submit a ticket directly on [**GitHub Issues**](https://github.com/ubaidull123/Kivora/issues).
