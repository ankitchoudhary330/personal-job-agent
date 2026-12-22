"""
Email writer — drafts professional job-related emails using the local LLM.
"""

import json
from pathlib import Path
from agent.ollama_client import ask

PROFILE_PATH = Path(__file__).parent.parent / "profile.json"


def load_profile() -> dict:
    with open(PROFILE_PATH) as f:
        return json.load(f)


def _base_context() -> str:
    p = load_profile()
    return f"Sender: {p['name']}, {p['current_title']} | Email: {p['email']}"


def follow_up_email(company: str, role: str, days_since_apply: int = 7) -> str:
    """Draft a follow-up email after submitting an application."""
    prompt = f"""
Write a brief, professional follow-up email for a job application.

{_base_context()}
Company: {company}
Role: {role}
Applied: {days_since_apply} days ago

Guidelines:
- Subject line included
- 3-4 sentences max
- Polite, confident, not desperate
- Express continued interest, ask about timeline
- Do NOT start with "I hope this email finds you well"
"""
    return ask(prompt)


def thank_you_email(interviewer_name: str, company: str, role: str, interview_highlights: str = "") -> str:
    """Draft a post-interview thank-you email."""
    prompt = f"""
Write a personalized thank-you email after a job interview.

{_base_context()}
Interviewer: {interviewer_name}
Company: {company}
Role: {role}
Interview highlights to reference: {interview_highlights if interview_highlights else "general technical discussion"}

Guidelines:
- Subject line included
- Send within 24 hours tone
- Reference something specific from the interview
- Reaffirm interest and fit
- 3-4 sentences, warm but professional
"""
    return ask(prompt)


def recruiter_outreach(recruiter_name: str, company: str, role: str) -> str:
    """Draft a cold outreach message to a recruiter on LinkedIn or email."""
    profile = load_profile()
    prompt = f"""
Write a short, compelling cold outreach message to a recruiter.

{_base_context()}
Skills: {', '.join(profile['skills'])}
Recruiter: {recruiter_name}
Company: {company}
Role I'm targeting: {role}

Format: LinkedIn message (under 300 characters for connection request note, or full message if already connected)
Tone: Direct, specific, no fluff
Show: 1 relevant achievement, genuine interest in the company
Do NOT use: "I came across your profile" or "I'm reaching out because"
"""
    return ask(prompt)


def negotiate_offer(company: str, role: str, offered_salary: int, target_salary: int) -> str:
    """Draft a salary negotiation email."""
    prompt = f"""
Write a professional salary negotiation email.

{_base_context()}
Company: {company}
Role: {role}
Offer received: ${offered_salary:,}
Target salary: ${target_salary:,}

Guidelines:
- Express genuine excitement about the offer first
- Make the counter offer clearly and confidently
- Provide brief justification (market rate, experience)
- Keep the door open, collaborative tone
- Under 200 words
"""
    return ask(prompt)
