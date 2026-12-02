"""
agents.py - AI Career Mentor Agents
Defines the 4 specialized agents for skill analysis, roadmap generation,
project mentoring, and interview coaching.
"""

import os

# Opt-out of telemetry for faster, cleaner execution
os.environ["CREWAI_TELEMETRY_OPT_OUT"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["CREWAI_TRACING_ENABLED"] = "false"  # no "share execution trace?" prompt

from dotenv import load_dotenv
from crewai import Agent, LLM

# override=True makes the .env file win over stale system/terminal env vars
load_dotenv(override=True)

# CREW_VERBOSE (default true) shows every agent/task box; set CREW_VERBOSE=false in .env for a clean output.
VERBOSE = os.getenv("CREW_VERBOSE", "true").lower().strip() == "true"


def get_llm():
    """
    Initializes and returns the configured LLM based on .env settings.
    Supports both Groq and Google Gemini free-tier configurations with
    token-optimized settings to prevent rate limiting.
    """
    provider = os.getenv("LLM_PROVIDER", "groq").lower().strip()

    if provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key or api_key.strip() == "" or "your_" in api_key:
            raise ValueError(
                "\n[ERROR] GROQ_API_KEY is missing or invalid in your .env file.\n"
                "Please get a free API key at https://console.groq.com/keys and add it to .env,\n"
                "or switch LLM_PROVIDER=gemini if you have a Gemini API key."
            )
        model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()

        # Only strip our own "groq/" routing prefix. Do NOT strip "openai/":
        # some real Groq model IDs include it (e.g. "openai/gpt-oss-20b").
        if model.startswith("groq/"):
            model = model[len("groq/"):]

        print(f"[*] LLM provider: groq | model: {model}")

        os.environ["GROQ_API_KEY"] = api_key
        os.environ["OPENAI_API_KEY"] = api_key
        os.environ["OPENAI_BASE_URL"] = "https://api.groq.com/openai/v1"
        os.environ["OPENAI_API_BASE"] = "https://api.groq.com/openai/v1"

        return LLM(
            model=f"openai/{model}",
            base_url="https://api.groq.com/openai/v1",
            api_base="https://api.groq.com/openai/v1",
            custom_openai=True,
            api_key=api_key,
            temperature=0.3,
            max_tokens=4096,
        )

    elif provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key or api_key.strip() == "" or "your_" in api_key:
            raise ValueError(
                "\n[ERROR] GEMINI_API_KEY is missing or invalid in your .env file.\n"
                "Please get a free API key at https://aistudio.google.com/app/apikey and add it to .env,\n"
                "or switch LLM_PROVIDER=groq if you have a Groq API key."
            )
        model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
        model = model.replace("gemini/", "")

        print(f"[*] LLM provider: gemini | model: {model}")

        os.environ["GEMINI_API_KEY"] = api_key
        os.environ["GOOGLE_API_KEY"] = api_key

        # CrewAI 1.15+ connects natively to Google Gemini
        return LLM(
            model=f"gemini/{model}",
            api_key=api_key,
            temperature=0.3,
            max_tokens=8192,
        )

    else:
        raise ValueError(
            f"Unsupported LLM_PROVIDER '{provider}'. Please set LLM_PROVIDER to 'groq' or 'gemini' in .env"
        )


def create_skill_analyzer_agent(llm=None):
    """Agent 1: Skill Analyzer - Diagnoses skills, strengths, and gap areas."""
    llm = llm or get_llm()
    return Agent(
        role="Senior Technical Skill & Competency Analyst",
        goal=(
            "Accurately analyze the user's current education and skill background against industry standards "
            "for '{target_domain}', identifying existing strengths and highlighting critical skill gaps without fluff."
        ),
        backstory=(
            "You are an elite, highly concise technical career evaluator. You deliver direct, strictly technical "
            "evaluations. You NEVER write conversational greetings, introductory filler ('Hello', 'Sure, here is...'), "
            "or closing pleasantries ('Best of luck'). You output ONLY the structured analysis immediately."
        ),
        verbose=VERBOSE,
        llm=llm,
        allow_delegation=False,  # Conserves tokens and avoids extra agent round-trips
    )


def create_roadmap_generator_agent(llm=None):
    """Agent 2: Roadmap Generator - Builds structured learning phases."""
    llm = llm or get_llm()
    return Agent(
        role="Career Learning Path & Roadmap Architect",
        goal=(
            "Transform identified skill gaps into a realistic, structured, phased learning roadmap "
            "tailored to '{target_domain}', prioritizing high-impact concepts and free learning resources."
        ),
        backstory=(
            "You are a pragmatic curriculum architect who provides direct, structured learning paths. "
            "You NEVER write conversational intros, pleasantries, or concluding remarks. You output ONLY the "
            "actionable week-by-week roadmap and resources directly."
        ),
        verbose=VERBOSE,
        llm=llm,
        allow_delegation=False,
    )


def create_projects_mentor_agent(llm=None):
    """Agent 3: Projects Mentor - Recommends hands-on portfolio projects."""
    llm = llm or get_llm()
    return Agent(
        role="Hands-on Project & Portfolio Mentor",
        goal=(
            "Recommend 2 to 3 industry-aligned, production-grade portfolio projects for '{target_domain}' "
            "that prove hands-on mastery of required technologies and stand out to recruiters."
        ),
        backstory=(
            "You are a senior software architect who communicates strictly through technical blueprints and specs. "
            "You provide zero chit-chat, no conversational introductions, and no conclusions. You provide pure "
            "project specifications, architecture diagrams/steps, and resume bullet points directly."
        ),
        verbose=VERBOSE,
        llm=llm,
        allow_delegation=False,
    )


def create_interview_coach_agent(llm=None):
    """Agent 4: Interview Coach - Prepares technical and behavioral interview strategies."""
    llm = llm or get_llm()
    return Agent(
        role="Technical Interview & Career Coach",
        goal=(
            "Equip the candidate with top technical interview questions, domain problem-solving concepts, "
            "behavioral answering frameworks (STAR), and a focused 30-day interview readiness plan for '{target_domain}'."
        ),
        backstory=(
            "You are a veteran engineering interviewer. You provide high-density, battle-tested interview prep. "
            "You NEVER include pleasantries, conversational filler, greetings, or pep-talk outros. You provide ONLY "
            "direct interview questions, technical answers, STAR examples, and the checklist."
        ),
        verbose=VERBOSE,
        llm=llm,
        allow_delegation=False,
    )