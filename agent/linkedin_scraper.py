"""
LinkedIn job scraper — uses LinkedIn's public guest search page.
No login, no API key, no cookies required. Works immediately.
"""

import json
import re
import time
import random
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from agent.ollama_client import ask

PROFILE_PATH = Path(__file__).parent.parent / "profile.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# LinkedIn time filters
TIME_FILTERS = {
    "day":   "r86400",
    "week":  "r604800",
    "month": "r2592000",
}

# Work type filters
WORK_FILTERS = {
    "remote":  "2",
    "hybrid":  "3",
    "on-site": "1",
    "onsite":  "1",
}


def load_profile() -> dict:
    with open(PROFILE_PATH) as f:
        return json.load(f)


def scrape_linkedin(
    keywords: str = None,
    location: str = "India",
    limit: int = 20,
    time_filter: str = "week",
    work_type: str = None,
) -> list[dict]:
    """
    Scrape LinkedIn public job search — no login needed.
    LinkedIn shows up to 25 jobs per page on the guest search page.
    """
    profile = load_profile()

    if not keywords:
        keywords = profile["target_roles"][0]
    if not work_type:
        work_type = profile["job_preferences"].get("work_type", "remote")

    time_code = TIME_FILTERS.get(time_filter, "r604800")
    work_code = WORK_FILTERS.get(work_type.lower(), "2")

    all_jobs: dict[str, dict] = {}
    start = 0
    page_size = 25

    print(f"\n🔗 Scraping LinkedIn (public): '{keywords}' | {location} | {work_type}")

    while len(all_jobs) < limit:
        url = (
            f"https://www.linkedin.com/jobs/search/"
            f"?keywords={requests.utils.quote(keywords)}"
            f"&location={requests.utils.quote(location)}"
            f"&f_TPR={time_code}"
            f"&f_WT={work_code}"
            f"&start={start}"
        )

        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code != 200:
                print(f"   ⚠️  HTTP {resp.status_code}")
                break
        except requests.RequestException as e:
            print(f"   ❌ Request error: {e}")
            break

        soup  = BeautifulSoup(resp.text, "lxml")
        cards = soup.select("div.base-card")

        if not cards:
            break

        print(f"   Page {start//page_size + 1}: {len(cards)} listings")

        for card in cards:
            try:
                # Title + URL
                title_el = card.select_one("h3.base-search-card__title")
                link_el  = card.select_one("a.base-card__full-link")
                title    = title_el.get_text(strip=True) if title_el else ""
                job_url  = link_el.get("href", "").split("?")[0] if link_el else ""

                # Company
                company_el = card.select_one("h4.base-search-card__subtitle a") \
                          or card.select_one("h4.base-search-card__subtitle")
                company    = company_el.get_text(strip=True) if company_el else ""

                # Location
                loc_el   = card.select_one("span.job-search-card__location")
                location_ = loc_el.get_text(strip=True) if loc_el else ""

                # Date
                date_el = card.select_one("time")
                date    = date_el.get("datetime", "") if date_el else ""

                # Job ID from data attribute
                job_id = card.get("data-entity-urn", "").split(":")[-1]

                # Build clean public URL using job_id — avoids LinkedIn auth wall
                if job_id:
                    clean_url = f"https://www.linkedin.com/jobs/view/{job_id}/?trk=public_jobs_jserp-result_search-card"
                else:
                    clean_url = job_url  # fallback to scraped URL

                if title and job_id:
                    key = job_id
                    all_jobs[key] = {
                        "title":       title,
                        "company":     company,
                        "location":    location_,
                        "description": "",
                        "url":         clean_url,
                        "date":        date,
                        "job_id":      job_id,
                        "salary":      "",
                        "source":      "linkedin",
                    }
            except Exception:
                continue

        if len(cards) < page_size:
            break  # No more pages

        start += page_size
        time.sleep(random.uniform(1.5, 2.5))  # polite delay

    jobs = list(all_jobs.values())[:limit]
    print(f"   Total collected: {len(jobs)} jobs")
    return jobs


def fetch_job_description(job_id: str) -> str:
    """Fetch the description from a LinkedIn job detail page."""
    if not job_id:
        return ""
    url = f"https://www.linkedin.com/jobs/view/{job_id}/?trk=public_jobs_jserp-result_search-card"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(resp.text, "lxml")
        desc_el = (
            soup.select_one("div.show-more-less-html__markup")
            or soup.select_one("div.description__text")
            or soup.select_one("section.description")
        )
        if desc_el:
            return desc_el.get_text(separator=" ", strip=True)[:800]
    except Exception:
        pass
    return ""


def score_linkedin_jobs(jobs: list[dict]) -> list[dict]:
    """Score each job against profile using llama3.2."""
    profile = load_profile()
    scored  = []

    print(f"\n🤖 Scoring {len(jobs)} LinkedIn jobs with llama3.2...\n")
    for job in jobs:
        prompt = f"""
Score this LinkedIn job listing from 1-10 for fit with this candidate.

Candidate:
- Target roles: {', '.join(profile['target_roles'])}
- Skills: {', '.join(profile['skills'][:15])}
- Experience: {profile['years_experience']} years
- Preference: {profile['job_preferences']['work_type']}

Job:
Title: {job['title']}
Company: {job['company']}
Location: {job['location']}
Description: {job.get('description', '')[:400]}

Respond ONLY in JSON:
{{"score": <1-10>, "reason": "<one sentence>", "match": "<Strong|Medium|Weak>"}}
"""
        try:
            raw   = ask(prompt)
            start = raw.find("{")
            end   = raw.rfind("}") + 1
            job.update(json.loads(raw[start:end]))
        except Exception:
            job.update({"score": 0, "reason": "Parse error", "match": "Unknown"})
        scored.append(job)

    scored.sort(key=lambda x: x.get("score", 0), reverse=True)
    return scored


def find_linkedin_jobs(
    keywords: str = None,
    locations: list[str] = None,
    limit: int = 20,
    top_n: int = 5,
) -> list[dict]:
    """Full pipeline: scrape → score → return top N. No login needed."""
    profile  = load_profile()
    location = (locations or ["India"])[0]

    jobs = scrape_linkedin(keywords, location, limit)
    if not jobs:
        print("⚠️  No LinkedIn jobs found.")
        return []

    # Fetch descriptions for top candidates before scoring
    print("   Fetching job descriptions...")
    for job in jobs[:min(10, len(jobs))]:
        if job.get("job_id") and not job.get("description"):
            job["description"] = fetch_job_description(job["job_id"])
            time.sleep(0.5)

    scored = score_linkedin_jobs(jobs)
    return scored[:top_n]


# Keep these for backward compatibility
def ensure_linkedin_login() -> bool:
    return True  # No login needed anymore

def _get_chrome_profile() -> str:
    return "public"  # No profile needed
