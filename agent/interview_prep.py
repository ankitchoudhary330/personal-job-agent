"""
Interview prep tool — generates role-specific questions and model answers
using the local LLM.
"""

import json
from pathlib import Path
from agent.ollama_client import ask

PROFILE_PATH = Path(__file__).parent.parent / "profile.json"


def load_profile() -> dict:
    with open(PROFILE_PATH) as f:
        return json.load(f)


def generate_questions(job_title: str, company: str, job_description: str = "", num: int = 10) -> str:
    """Generate likely interview questions for a role."""
    profile = load_profile()

    prompt = f"""
You are an expert technical interviewer. Generate realistic interview questions for this candidate and role.

## Candidate
Title: {profile['current_title']}
Skills: {', '.join(profile['skills'])}
Experience: {profile['years_experience']} years

## Role
Title: {job_title}
Company: {company}
{'Description: ' + job_description if job_description else ''}

Generate {num} interview questions covering:
- 3-4 technical/skills questions specific to the role
- 2-3 behavioral questions (use STAR method)
- 2 situational/problem-solving questions
- 1 question about the company/industry
- 1 "why this role/company" question

For each question, provide a strong model answer based on the candidate's background.
Format as numbered list with question then "Model Answer:" below each.
"""
    print(f"🎯 Generating interview questions for {job_title} at {company}...")
    return ask(prompt)


def mock_interview(job_title: str, company: str):
    """Run an interactive mock interview in the terminal."""
    profile = load_profile()
    console_print = print

    console_print(f"\n{'='*60}")
    console_print(f"🎙️  MOCK INTERVIEW: {job_title} at {company}")
    console_print(f"{'='*60}")
    console_print("Type your answer after each question. Type 'quit' to stop.\n")

    questions_text = generate_questions(job_title, company, num=5)
    # Extract just the questions
    lines = questions_text.split("\n")
    questions = [l for l in lines if l.strip() and l[0].isdigit()]

    for i, question in enumerate(questions[:5], 1):
        console_print(f"\n📌 Question {i}:")
        console_print(question)
        answer = input("\nYour answer: ").strip()

        if answer.lower() == "quit":
            break

        # LLM feedback on the answer
        feedback_prompt = f"""
You are an interview coach. Give brief, constructive feedback on this interview answer.

Question: {question}
Candidate's Answer: {answer}
Role: {job_title} at {company}
Candidate Skills: {', '.join(profile['skills'])}

Provide:
1. What was strong (1-2 sentences)
2. What to improve (1-2 sentences)
3. A better phrasing or addition (optional, 1-2 sentences)

Be direct and actionable, not generic.
"""
        console_print("\n💬 Feedback:")
        feedback = ask(feedback_prompt)
        console_print(feedback)
        console_print("-" * 40)

    console_print("\n✅ Mock interview complete!")


def research_company(company: str, role: str) -> str:
    """Generate research questions and talking points about a company."""
    prompt = f"""
I have an interview at {company} for the role of {role}.

Generate:
1. 5 smart questions I should ask the interviewer (shows genuine interest + research)
2. 5 key things to research about {company} before the interview
3. 3 potential concerns they might have about me and how to address them proactively

Be specific to {company} and the {role} role, not generic advice.
"""
    print(f"🔎 Researching {company} for {role} interview...")
    return ask(prompt)
