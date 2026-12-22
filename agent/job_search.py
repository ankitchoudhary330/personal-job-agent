"""
Job search tool — searches DuckDuckGo for job listings
and uses the local LLM to score and summarize results.
"""

import json
from pathlib import Path
from duckduckgo_search import DDGS
from agent.ollama_client import ask

PROFILE_PATH = Path(__file__).parent.parent / "profile.json"


def load_profile() -> dict:
    with open(PROFILE_PATH) as f:
        return json.load(f)


def search_jobs(query: str = None, max_results: int = 10) -> list[dict]:
    """Search DuckDuckGo for job listings matching the profile."""
    profile = load_profile()

    if not query:
        roles = " OR ".join(f'"{r}"' for r in profile["target_roles"])
        location = profile["job_preferences"].get("work_type", "remote")
        query = f"job openings {roles} {location} site:linkedin.com OR site:indeed.com OR site:greenhouse.io"

    print(f"\n🔍 Searching: {query}\n")
    results = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=max_results):
            results.append({
                "title": r.get("title", ""),
                "url": r.get("href", ""),
                "snippet": r.get("body", ""),
            })
    return results


def score_jobs(jobs: list[dict]) -> list[dict]:
    """Use the LLM to score each job against the profile."""
    profile = load_profile()
    scored = []

    print("🤖 Scoring jobs with llama3.2...\n")
    for job in jobs:
        prompt = f"""
You are a job matching assistant. Score this job listing from 1-10 based on fit.

## Candidate Profile
- Target roles: {', '.join(profile['target_roles'])}
- Skills: {', '.join(profile['skills'])}
- Preference: {profile['job_preferences']['work_type']}, min salary ${profile['job_preferences']['min_salary']:,}
- Avoid: {', '.join(profile['job_preferences']['avoid'])}

## Job Listing
Title: {job['title']}
URL: {job['url']}
Description: {job['snippet']}

Respond ONLY in this JSON format:
{{
  "score": <1-10>,
  "reason": "<one sentence>",
  "match": "<Strong|Medium|Weak>"
}}
"""
        try:
            raw = ask(prompt)
            # Extract JSON from response
            start = raw.find("{")
            end = raw.rfind("}") + 1
            parsed = json.loads(raw[start:end])
            job.update(parsed)
        except Exception:
            job.update({"score": 0, "reason": "Could not parse", "match": "Unknown"})
        scored.append(job)

    scored.sort(key=lambda x: x.get("score", 0), reverse=True)
    return scored


def find_jobs(query: str = None, top_n: int = 5) -> list[dict]:
    """Full pipeline: search → score → return top N."""
    jobs = search_jobs(query)
    scored = score_jobs(jobs)
    return scored[:top_n]
