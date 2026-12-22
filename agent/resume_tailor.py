"""
Resume & cover letter tailor — rewrites content to match a specific job description.
Saves output to data/resumes/ and data/cover_letters/
"""

import json
import re
from pathlib import Path
from datetime import datetime
from agent.ollama_client import ask

PROFILE_PATH = Path(__file__).parent.parent / "profile.json"
RESUMES_DIR = Path(__file__).parent.parent / "data" / "resumes"
COVERS_DIR = Path(__file__).parent.parent / "data" / "cover_letters"

RESUMES_DIR.mkdir(parents=True, exist_ok=True)
COVERS_DIR.mkdir(parents=True, exist_ok=True)


def load_profile() -> dict:
    with open(PROFILE_PATH) as f:
        return json.load(f)


def tailor_resume(job_title: str, company: str, job_description: str) -> str:
    """Generate a tailored resume summary + bullet points for a specific job."""
    profile = load_profile()

    prompt = f"""
You are an expert resume writer. Tailor this candidate's resume for the specific job below.

## Candidate Profile
Name: {profile['name']}
Current Title: {profile['current_title']}
Experience: {profile['years_experience']} years
Skills: {', '.join(profile['skills'])}
Summary: {profile['summary']}

Past Experience:
{json.dumps(profile['experience'], indent=2)}

Education: {profile['education']['degree']} from {profile['education']['university']} ({profile['education']['year']})

## Target Job
Title: {job_title}
Company: {company}
Description:
{job_description}

## Instructions
1. Write a tailored professional summary (3-4 sentences) that speaks directly to this role.
2. Rewrite experience bullet points to emphasize the most relevant skills.
3. Add any keywords from the job description that honestly apply to the candidate.
4. Keep it honest — do not invent experience.
5. Format as clean Markdown.

Output the full tailored resume in Markdown.
"""

    print(f"✍️  Tailoring resume for {job_title} at {company}...")
    result = ask(prompt)

    # Save to file
    slug = re.sub(r"[^a-z0-9]+", "-", f"{company}-{job_title}".lower())
    timestamp = datetime.now().strftime("%Y%m%d-%H%M")
    filename = RESUMES_DIR / f"{timestamp}-{slug}.md"
    filename.write_text(result)
    print(f"💾 Resume saved → {filename}")
    return result


def write_cover_letter(job_title: str, company: str, job_description: str) -> str:
    """Generate a personalized cover letter for a specific job."""
    profile = load_profile()

    prompt = f"""
You are an expert cover letter writer. Write a compelling, personalized cover letter.

## Candidate
Name: {profile['name']}
Email: {profile['email']}
Title: {profile['current_title']}
Skills: {', '.join(profile['skills'])}
Summary: {profile['summary']}

## Job
Title: {job_title}
Company: {company}
Description:
{job_description}

## Instructions
- Opening: hook that shows genuine interest in THIS company (not generic)
- Middle: 2-3 paragraphs connecting candidate's specific experience to job requirements
- Closing: confident call to action
- Tone: professional but human, not stiff
- Length: 3-4 paragraphs, under 350 words
- Do NOT use clichés like "I am writing to apply..." or "I am a passionate..."

Output only the cover letter text, no extra commentary.
"""

    print(f"📝 Writing cover letter for {job_title} at {company}...")
    result = ask(prompt)

    slug = re.sub(r"[^a-z0-9]+", "-", f"{company}-{job_title}".lower())
    timestamp = datetime.now().strftime("%Y%m%d-%H%M")
    filename = COVERS_DIR / f"{timestamp}-{slug}.md"
    filename.write_text(result)
    print(f"💾 Cover letter saved → {filename}")
    return result
