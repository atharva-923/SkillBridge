"""
main.py - Multi-Agent Skill Analyser (AI Career Mentor)
Orchestrates the CrewAI pipeline:
1. Gathers candidate profile details (Name, Education, Current Skills, Target Domain)
2. Configures the 4 specialized agents
3. Builds the 4 sequential tasks with contextual linking
4. Runs the Crew and saves the complete career plan to a markdown report
"""

import os
import sys

# Opt-out of telemetry for faster, cleaner terminal execution
os.environ["CREWAI_TELEMETRY_OPT_OUT"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["CREWAI_TRACING_ENABLED"] = "false"  # no "share execution trace?" prompt

from datetime import datetime
from dotenv import load_dotenv
from crewai import Crew, Process

# Import agents and task factories
from agents import (
    VERBOSE,
    get_llm,
    create_skill_analyzer_agent,
    create_roadmap_generator_agent,
    create_projects_mentor_agent,
    create_interview_coach_agent,
)
from tasks import (
    create_skill_analysis_task,
    create_roadmap_task,
    create_projects_task,
    create_interview_strategy_task,
)

# Load environment variables from .env (override=True so .env beats stale system env vars)
load_dotenv(override=True)


def validate_environment():
    """Validates that necessary API keys are present in .env."""
    provider = os.getenv("LLM_PROVIDER", "groq").lower().strip()
    
    if provider == "groq":
        key = os.getenv("GROQ_API_KEY", "").strip()
        if not key or "your_" in key:
            print("\n" + "=" * 70)
            print(" [!] CONFIGURATION NOTICE: GROQ_API_KEY NOT FOUND")
            print("=" * 70)
            print("Please open the '.env' file in this folder and paste your Groq API key:")
            print("  GROQ_API_KEY=gsk_...")
            print("Free API keys can be generated at: https://console.groq.com/keys")
            print("Or switch LLM_PROVIDER=gemini if you have a Gemini API key.")
            print("=" * 70 + "\n")
            sys.exit(1)
    elif provider == "gemini":
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key or "your_" in key:
            print("\n" + "=" * 70)
            print(" [!] CONFIGURATION NOTICE: GEMINI_API_KEY NOT FOUND")
            print("=" * 70)
            print("Please open the '.env' file in this folder and paste your Gemini API key:")
            print("  GEMINI_API_KEY=AIzaSy...")
            print("Free API keys can be generated at: https://aistudio.google.com/app/apikey")
            print("Or switch LLM_PROVIDER=groq if you have a Groq API key.")
            print("=" * 70 + "\n")
            sys.exit(1)
    else:
        print(f"\n[!] Invalid LLM_PROVIDER '{provider}'. Must be 'groq' or 'gemini'.")
        sys.exit(1)


def get_user_inputs():
    """Collects candidate details interactively with smart defaults."""
    print("\n" + "=" * 70)
    print("       AI CAREER MENTOR - MULTI-AGENT SKILL ANALYSER")
    print("=" * 70)
    print("Please provide the candidate profile details below.")
    print("(Press [Enter] without typing to use default sample values)\n")

    name = input("1. Enter Candidate Name [Default: Atharva]: ").strip()
    if not name:
        name = "Atharva"

    education = input(
        "2. Enter Education/Degree [Default: B.Tech in Computer Science]: "
    ).strip()
    if not education:
        education = "B.Tech in Computer Science"

    current_skills = input(
        "3. Enter Current Skills [Default: Python, Basic SQL, Git, Intro Machine Learning]: "
    ).strip()
    if not current_skills:
        current_skills = "Python, Basic SQL, Git, Intro Machine Learning"

    target_domain = input(
        "4. Enter Interested Domain/Role [Default: Agentic AI & Generative AI Engineer]: "
    ).strip()
    if not target_domain:
        target_domain = "Agentic AI & Generative AI Engineer"

    print("\n" + "-" * 70)
    print("Candidate Profile Summary:")
    print(f"  • Name            : {name}")
    print(f"  • Education       : {education}")
    print(f"  • Current Skills  : {current_skills}")
    print(f"  • Target Domain   : {target_domain}")
    print(f"  • Active Provider : {os.getenv('LLM_PROVIDER', 'groq').upper()}")
    print("-" * 70 + "\n")

    return {
        "name": name,
        "education": education,
        "current_skills": current_skills,
        "target_domain": target_domain,
    }


def main():
    # Step 1: Validate environment variables
    validate_environment()

    # Step 2: Collect user inputs
    inputs = get_user_inputs()

    print("[*] Initializing LLM and specialized agents...")
    llm = get_llm()

    # Initialize 4 Agents
    skill_analyzer = create_skill_analyzer_agent(llm=llm)
    roadmap_generator = create_roadmap_generator_agent(llm=llm)
    projects_mentor = create_projects_mentor_agent(llm=llm)
    interview_coach = create_interview_coach_agent(llm=llm)

    print("[*] Building sequential tasks and contextual pipeline...")
    # Initialize 4 Tasks with context chaining
    task_skill_analysis = create_skill_analysis_task(skill_analyzer)
    task_roadmap = create_roadmap_task(roadmap_generator, context_tasks=[task_skill_analysis])
    task_projects = create_projects_task(
        projects_mentor, context_tasks=[task_skill_analysis, task_roadmap]
    )
    task_interview = create_interview_strategy_task(
        interview_coach, context_tasks=[task_skill_analysis, task_roadmap, task_projects]
    )

    # Step 3: Assemble Crew
    career_mentor_crew = Crew(
        agents=[
            skill_analyzer,
            roadmap_generator,
            projects_mentor,
            interview_coach,
        ],
        tasks=[
            task_skill_analysis,
            task_roadmap,
            task_projects,
            task_interview,
        ],
        process=Process.sequential,
        verbose=VERBOSE,
    )

    print("\n[*] Running the 4 agents (analysis -> roadmap -> projects -> interview prep)...")
    print("[*] This takes about a minute, please wait...\n")

    start_time = datetime.now()
    result = career_mentor_crew.kickoff(inputs=inputs)
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    print("\n" + "=" * 70)
    print(f" [*] EXECUTION COMPLETED IN {duration:.2f} SECONDS")
    print("=" * 70 + "\n")

    # Step 4: Extract and format all 4 sequential outputs
    section_headers = [
        "1. Skill & Gap Analysis",
        "2. Phased Learning Roadmap",
        "3. Hands-on Portfolio Projects & Learning Path",
        "4. Interview Preparation Strategy & 30-Day Plan",
    ]

    combined_sections = []
    if hasattr(result, "tasks_output") and result.tasks_output:
        for idx, task_out in enumerate(result.tasks_output):
            title = (
                section_headers[idx]
                if idx < len(section_headers)
                else f"Task {idx + 1} Output"
            )
            raw_text = task_out.raw if hasattr(task_out, "raw") else str(task_out)
            combined_sections.append(f"## {title}\n\n{raw_text}")
        full_report_body = "\n\n---\n\n".join(combined_sections)
    else:
        full_report_body = str(result)

    # Step 5: Display final consolidated report on the terminal
    print("\n" + "#" * 70)
    print("               FINAL CAREER MENTOR REPORT")
    print("#" * 70 + "\n")
    print(full_report_body)

    # Step 6: Save the complete report to a markdown (.md) file
    sanitized_name = inputs["name"].lower().strip().replace(" ", "_")
    output_filename = f"career_plan_{sanitized_name}.md"

    report_content = f"""# AI Career Mentor: Comprehensive Career Strategy & Skill Analysis

| Profile Attribute | Details |
|---|---|
| **Candidate Name** | {inputs['name']} |
| **Education / Degree** | {inputs['education']} |
| **Current Skills** | {inputs['current_skills']} |
| **Target Career Domain** | {inputs['target_domain']} |
| **Generated On** | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} |
| **Active LLM Provider** | {os.getenv('LLM_PROVIDER', 'groq').upper()} |

---

{full_report_body}
"""

    with open(output_filename, "w", encoding="utf-8") as f:
        f.write(report_content)

    print("\n" + "=" * 70)
    print(f" [SUCCESS] Markdown file created successfully:")
    print(f"   --> {output_filename}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()