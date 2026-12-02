# SkillBridge: Career Progression & Skill Readiness Platform

SkillBridge helps learners and developers bridge the gap between their current skillset and their target engineering role. Given your educational background, current skills, and target domain, it builds a structured skill-gap assessment, phased learning roadmap, portfolio project blueprints, and interview readiness plan.

---

## Architecture Overview

The pipeline consists of **4 specialized stages** executing sequentially with context passing:

```mermaid
flowchart TD
    User["User Profile Input\n(Name, Education, Skills, Target Domain)"] --> Agent1["1. Skill & Gap Analysis"]
    Agent1 --> Agent2["2. Phased Learning Roadmap"]
    Agent1 & Agent2 --> Agent3["3. Portfolio Projects"]
    Agent1 & Agent2 & Agent3 --> Agent4["4. Interview Strategy & 30-Day Plan"]
    Agent4 --> Output["Career Plan Report\n(career_plan_<name>.md)"]
```

### Core Pipeline (`agents.py` & `tasks.py`)
1. **Skill & Gap Analysis** — Evaluates background against industry standards to surface transferable strengths, critical skill gaps, baseline readiness, and priority focus areas.
2. **Phased Learning Roadmap** — Produces a structured 3-phase progression (Foundations → Core Proficiencies → Production Standards) with free resources and measurable milestones.
3. **Portfolio Projects** — Designs 2–3 production-grade projects combining existing skills with target role requirements, complete with tech stacks, architecture steps, and resume bullets.
4. **Interview Strategy** — Compiles high-yield technical Q&As, a practical system design scenario, a STAR behavioral story, and a 30-day preparation checklist.

---

## Project Structure

```text
SkillBridge/
│
├── app.py               # Web workspace server & REST endpoints
├── main.py              # Interactive CLI entry point & CrewAI orchestration
├── planner_service.py   # Career plan generation, loading & progress tracking
├── report_parser.py     # Structured Markdown report parser & exporter
├── insights_service.py  # Natural-language plan search, next-focus & answer review
├── agents.py            # Agent definitions & LLM provider setup (Groq / Gemini)
├── tasks.py             # Sequential task definitions with context chaining
├── static/              # SkillBridge career workspace UI (HTML, CSS, JS)
├── tests/               # Unit and API test suite
├── requirements.txt     # Python dependencies
├── .env.example         # Environment variable template
└── .env                 # Local API keys (git-ignored)
```

---

## Quickstart Guide

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Your API Key in `.env`
Open `.env` and set your preferred provider (`groq` or `gemini`) and corresponding key:

#### Option A: Groq (Recommended for fast execution)
Get a free key at [Groq Console](https://console.groq.com/keys):
```env
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_your_actual_key_here
GROQ_MODEL=groq/llama-3.3-70b-versatile
```

#### Option B: Google Gemini
Get a free key at [Google AI Studio](https://aistudio.google.com/app/apikey):
```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=AIzaSy_your_actual_key_here
GEMINI_MODEL=gemini/gemini-2.0-flash
```

### 3. Run the SkillBridge Web Workspace
```bash
python app.py
```
Then open `http://127.0.0.1:8000` in your browser to:
- Inspect your skill strengths, critical gaps, readiness level, and priority focus areas
- Search and explore any part of your plan using natural-language queries
- Track completed roadmap topics, milestones, and 30-day checklist weeks
- Analyze tailored next steps as your progress updates
- Practice interview answers with structured technical feedback
- Build and export new personalized career plans

### 4. Or Run the CLI Pipeline
```bash
python main.py
```
Enter your candidate profile details (or press **Enter** for sample defaults) to generate a complete Markdown report at `career_plan_<name>.md`.

### 5. Run Tests
```bash
python -m unittest discover -s tests -v
```