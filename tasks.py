"""
tasks.py - AI Career Mentor Tasks
Defines the 4 sequential tasks:
1. Skill Analysis
2. Roadmap Generation
3. Hands-on Project & Learning Path Design
4. Interview Strategy & Preparation
"""

from crewai import Task


def create_skill_analysis_task(agent):
    """
    Task 1: Detailed Skill & Gap Analysis
    Assigned to: Skill Analyzer Agent
    """
    return Task(
        description=(
            "Evaluate the candidate strictly and objectively:\n"
            "- Name: {name}\n"
            "- Education: {education}\n"
            "- Current Skills: {current_skills}\n"
            "- Target Domain: {target_domain}\n\n"
            "Requirements:\n"
            "1. Current Strengths & Transferable Skills: Explicit list relevant to {target_domain}.\n"
            "2. Critical Skill Gaps: Exact missing tools, frameworks, concepts, and libraries.\n"
            "3. Baseline Readiness Level: One of [Beginner, Intermediate, Transitioning] with concise 1-sentence rationale.\n"
            "4. Immediate Priority Focus: Top 3-4 skills to master first.\n\n"
            "CRITICAL FORMATTING RULE: Output ONLY direct technical markdown. Do NOT write any greeting, "
            "introductory remarks ('Here is the analysis...'), conversational filler, or closing pleasantries. "
            "Begin immediately with the first section heading."
        ),
        expected_output=(
            "Direct technical markdown report starting immediately with headings: "
            "### Current Strengths, ### Critical Skill Gaps, ### Readiness Level, and ### Priority Focus Areas. "
            "No conversational intro or outro."
        ),
        agent=agent,
    )


def create_roadmap_task(agent, context_tasks=None):
    """
    Task 2: Phased Career Learning Roadmap
    Assigned to: Roadmap Generator Agent
    """
    return Task(
        description=(
            "Using the skill analysis and identified gaps for {name}, create a structured phased roadmap "
            "for {target_domain}.\n\n"
            "Structure:\n"
            "- Phase 1: Foundations & Prerequisites (Estimated Weeks)\n"
            "- Phase 2: Core Domain Proficiencies (Estimated Weeks)\n"
            "- Phase 3: Advanced & Production Standards (Estimated Weeks)\n\n"
            "For each phase list: (a) Key Topics, (b) Recommended Free/Open Resources, (c) Measurable Milestone.\n\n"
            "CRITICAL FORMATTING RULE: Output ONLY the direct structured roadmap in markdown. "
            "Do NOT include any introductory sentences, conversational commentary, or concluding wishes. "
            "Begin immediately with the Phase 1 heading or markdown table."
        ),
        expected_output=(
            "Direct markdown roadmap with Phase 1, Phase 2, and Phase 3 breakdowns, topics, free resource links, "
            "and milestones. Completely free of conversational intros or outro filler."
        ),
        agent=agent,
        context=context_tasks,
    )


def create_projects_task(agent, context_tasks=None):
    """
    Task 3: Portfolio Projects & Hands-On Learning Path
    Assigned to: Projects Mentor Agent
    """
    return Task(
        description=(
            "Design exactly 2 to 3 practical, production-grade portfolio projects for {name} in {target_domain} "
            "that combine their existing skills ({current_skills}) with required target skills.\n\n"
            "For each project specify:\n"
            "1. Project Title & Problem Statement\n"
            "2. Tech Stack\n"
            "3. Architectural Components & Implementation Steps\n"
            "4. Resume Bullet Points (2 impact-focused bullets with action verbs)\n\n"
            "CRITICAL FORMATTING RULE: Output ONLY direct project specifications. Do NOT include any "
            "introductory phrases ('Here are the recommended projects...'), commentary, or concluding cheerleading. "
            "Start directly with Project 1."
        ),
        expected_output=(
            "Direct markdown project blueprints for 2-3 projects with titles, tech stacks, architectures, "
            "and resume bullet points. No conversational intro or outro."
        ),
        agent=agent,
        context=context_tasks,
    )


def create_interview_strategy_task(agent, context_tasks=None):
    """
    Task 4: Interview Preparation Strategy & Checklist
    Assigned to: Interview Coach Agent
    """
    return Task(
        description=(
            "Provide high-yield interview preparation for {name} targeting {target_domain}.\n\n"
            "Must include:\n"
            "1. Top 5-6 Technical Interview Questions: Question, core concept, expected technical answer.\n"
            "2. 1 Practical System Design / Scenario Question: Scenario problem and architecture approach.\n"
            "3. Behavioral / Project Storytelling: 1 concrete STAR framework example presenting their project/background.\n"
            "4. 30-Day Preparation Checklist: Concrete week-by-week checklist.\n\n"
            "CRITICAL FORMATTING RULE: Output ONLY direct technical interview prep content in markdown. "
            "Do NOT include any greetings, motivational pep-talks, introductory text, or concluding good luck wishes. "
            "Start directly with the first section heading."
        ),
        expected_output=(
            "Direct markdown interview prep guide covering technical Q&As, scenario question, STAR project story, "
            "and 30-day checklist. Completely free of conversational greetings, intros, or outros."
        ),
        agent=agent,
        context=context_tasks,
    )