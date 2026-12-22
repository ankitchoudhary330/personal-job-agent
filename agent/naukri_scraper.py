"""
India job scraper — searches for jobs on Naukri and other Indian job portals.

Naukri uses Akamai WAF + reCAPTCHA that blocks all headless browsers and
unauthenticated API calls. Two modes are available:

Mode 1 — Anonymous (default):
  Uses DuckDuckGo to search across Naukri, TimesJobs, and Shine.com.
  These sites are indexed by DuckDuckGo without JS rendering needed.

Mode 2 — Authenticated (direct Naukri, full results):
  Export your Naukri session cookies and add to .env as NAUKRI_COOKIES.
  Instructions in the .env file.
"""

import json
import os
import re
import time
import random
from pathlib import Path

from bs4 import BeautifulSoup
from agent.ollama_client import ask

PROFILE_PATH = Path(__file__).parent.parent / "profile.json"


def load_profile() -> dict:
    with open(PROFILE_PATH) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Mode 1: Shine.com scraper (server-rendered, works without login)
# ---------------------------------------------------------------------------

def _scrape_shine(keyword: str, location: str, max_results: int = 10) -> list[dict]:
    """
    Scrape Shine.com — server-rendered HTML, 20 job cards per page, no bot protection.
    Confirmed working via live inspection of DOM structure.
    """
    import requests

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    slug_q = re.sub(r"[^a-z0-9]+", "-", keyword.lower()).strip("-")
    slug_l = re.sub(r"[^a-z0-9]+", "-", location.lower()).strip("-")
    url = f"https://www.shine.com/job-search/{slug_q}-jobs-in-{slug_l}/"

    try:
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.status_code != 200:
            return []
    except Exception:
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    jobs = []

    # Job cards: <article class="result-card_card__...">
    # Note: class hash suffix changes (e.g. __p42UB), use prefix match
    cards = soup.find_all("article", class_=re.compile(r"result-card_card__"))

    for card in cards[:max_results]:
        try:
            # URL from schema.org meta tag inside card
            url_meta = card.find("meta", itemprop="url")
            job_url = url_meta.get("content", "") if url_meta else ""

            # Title — class contains result-card_role
            title_el = card.find(class_=re.compile(r"result-card_role__"))
            title = title_el.get_text(strip=True) if title_el else ""
            if not title:
                continue

            # Company
            company_el = card.find(class_=re.compile(r"result-card_company__"))
            company = company_el.get_text(strip=True) if company_el else ""

            # Meta items (experience, salary, location) — class result-card_meta-text__
            meta_items = card.find_all(class_=re.compile(r"result-card_meta-text__"))
            experience, salary, job_location = "", "", location
            for i, item in enumerate(meta_items):
                text = item.get_text(strip=True)
                if re.search(r"\d+.*yr|yrs|year", text, re.I):
                    experience = text
                elif re.search(r"lakh|lpa|lac|\d+\s*-\s*\d+", text, re.I):
                    salary = text
                elif i == 2:   # 3rd meta item is typically location
                    job_location = text

            # Skills — class result-card_skills-item__
            skill_items = card.find_all(class_=re.compile(r"result-card_skills-item__"))
            tags = [s.get_text(strip=True) for s in skill_items]

            # Date posted — class result-card_posted__
            date_el = card.find(class_=re.compile(r"result-card_posted__"))
            date = date_el.get_text(strip=True) if date_el else ""

            jobs.append({
                "title": title,
                "company": company,
                "location": job_location,
                "salary": salary,
                "experience": experience,
                "description": " | ".join(filter(None, [experience, salary, job_location, ", ".join(tags)])),
                "tags": tags,
                "date": date,
                "url": job_url or url,
                "source": "naukri",
                "_actual_source": "shine",
            })
        except Exception:
            continue

    return jobs


# ---------------------------------------------------------------------------
# Mode 2: Authenticated Playwright (requires NAUKRI_COOKIES in .env)
# ---------------------------------------------------------------------------

def _scrape_authenticated_naukri(keyword: str, location: str, experience: int, max_results: int) -> list[dict]:
    """Load Naukri with injected session cookies to bypass bot detection."""
    from dotenv import load_dotenv
    load_dotenv()
    cookies_json = os.getenv("NAUKRI_COOKIES", "")
    if not cookies_json:
        return []

    try:
        cookies = json.loads(cookies_json)
    except json.JSONDecodeError:
        print("   ⚠️  NAUKRI_COOKIES is not valid JSON")
        return []

    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError:
        return []

    slug = re.sub(r"[^a-z0-9]+", "-", keyword.lower()).strip("-")
    loc_slug = re.sub(r"[^a-z0-9]+", "-", location.lower()).strip("-")
    url = f"https://www.naukri.com/{slug}-jobs-in-{loc_slug}?experience={experience}&jobAge=7"

    jobs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-US",
            viewport={"width": 1280, "height": 800},
        )
        context.add_cookies([
            {
                "name": c.get("name", ""),
                "value": c.get("value", ""),
                "domain": c.get("domain", ".naukri.com"),
                "path": c.get("path", "/"),
            }
            for c in cookies
        ])
        page = context.new_page()
        try:
            page.goto(url, wait_until="networkidle", timeout=40000)
            page.wait_for_selector(".cust-job-tuple", timeout=15000)
            page.wait_for_timeout(2000)
            jobs = _parse_naukri_rendered_html(page.content(), max_results)
        except PWTimeout:
            print("   ⚠️  Naukri cookies may be expired — try re-exporting them")
        except Exception as e:
            print(f"   ⚠️  Error: {e}")
        finally:
            browser.close()

    return jobs


def _parse_naukri_rendered_html(html: str, limit: int) -> list[dict]:
    """Parse job cards from fully rendered Naukri HTML (confirmed class names from live DOM)."""
    soup = BeautifulSoup(html, "lxml")
    jobs = []
    cards = soup.find_all(class_="cust-job-tuple")

    for card in cards[:limit]:
        try:
            title_el = card.find("a", class_="title")
            title = title_el.get_text(strip=True) if title_el else ""
            if not title:
                continue

            jobs.append({
                "title": title,
                "company": (card.find(class_="comp-name") or BeautifulSoup("", "lxml")).get_text(strip=True),
                "location": (card.find(class_="loc") or BeautifulSoup("", "lxml")).get_text(strip=True),
                "salary": "",
                "experience": (card.find(class_="exp") or BeautifulSoup("", "lxml")).get_text(strip=True),
                "description": (card.find(class_="job-desc") or BeautifulSoup("", "lxml")).get_text(strip=True)[:600],
                "tags": [
                    li.get_text(strip=True)
                    for li in (card.find(class_="tags-gt") or BeautifulSoup("", "lxml")).find_all("li", class_="tag-li")
                ],
                "date": (card.find(class_="job-post-day") or BeautifulSoup("", "lxml")).get_text(strip=True),
                "url": title_el.get("href", ""),
                "source": "naukri",
                "_actual_source": "naukri_direct",
            })
        except Exception:
            continue

    return jobs


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def scrape_naukri(
    keywords: list[str] = None,
    locations: list[str] = None,
    max_per_query: int = 10,
) -> list[dict]:
    """
    Scrape India job listings.
    - If NAUKRI_COOKIES is set: direct Naukri scraping (most results)
    - Otherwise: TimesJobs + Shine.com (open Indian job portals)
    """
    from dotenv import load_dotenv
    load_dotenv()

    profile = load_profile()
    if not keywords:
        keywords = profile["target_roles"][:2]
    if not locations:
        india_locs = profile["job_preferences"].get("india_locations", [])
        locations = india_locs[:2] if india_locs else ["bangalore", "mumbai"]

    experience = profile.get("years_experience", 2)
    has_cookies = bool(os.getenv("NAUKRI_COOKIES", ""))
    all_jobs: dict[str, dict] = {}

    for keyword in keywords:
        for location in locations:
            jobs = []

            if has_cookies:
                print(f"\n🔍 Naukri (authenticated): '{keyword}' in '{location}'")
                jobs = _scrape_authenticated_naukri(keyword, location, experience, max_per_query)
            else:
                # Shine.com is server-rendered and works without login
                print(f"\n🔍 Shine.com (India jobs): '{keyword}' in '{location}'")
                jobs = _scrape_shine(keyword, location, max_results=max_per_query)
                print(f"   Found {len(jobs)} listings")

            for job in jobs:
                key = job.get("url") or f"{job['title']}|{job['company']}"
                all_jobs[key] = job

            time.sleep(random.uniform(1.5, 2.5))

    if not all_jobs and not has_cookies:
        print("\n💡 No results from Indian job portals right now.")
        print("   • To search Naukri directly: add NAUKRI_COOKIES to .env (instructions in .env file)")
        print("   • TimesJobs/Shine may be temporarily slow — try again shortly")

    return list(all_jobs.values())


def score_naukri_jobs(jobs: list[dict]) -> list[dict]:
    """Score each job against the profile using llama3.2."""
    profile = load_profile()
    scored = []

    print(f"\n🤖 Scoring {len(jobs)} India jobs with llama3.2...\n")
    for job in jobs:
        prompt = f"""
Score this job listing from 1-10 for fit with this candidate.

Candidate:
- Target roles: {', '.join(profile['target_roles'])}
- Skills: {', '.join(profile['skills'])}
- Experience: {profile['years_experience']} years

Job:
Title: {job['title']}
Company: {job['company']}
Location: {job['location']}
Experience required: {job.get('experience', 'not listed')}
Salary: {job.get('salary', 'not listed')}
Description: {job['description'][:400]}

Respond ONLY in JSON:
{{"score": <1-10>, "reason": "<one sentence>", "match": "<Strong|Medium|Weak>"}}
"""
        try:
            raw = ask(prompt)
            start, end = raw.find("{"), raw.rfind("}") + 1
            job.update(json.loads(raw[start:end]))
        except Exception:
            job.update({"score": 0, "reason": "Parse error", "match": "Unknown"})
        scored.append(job)

    scored.sort(key=lambda x: x.get("score", 0), reverse=True)
    return scored


def find_naukri_jobs(
    keywords: list[str] = None,
    locations: list[str] = None,
    top_n: int = 5,
) -> list[dict]:
    """Full pipeline: scrape India jobs → score → return top N."""
    jobs = scrape_naukri(keywords, locations)
    if not jobs:
        return []
    return score_naukri_jobs(jobs)[:top_n]
