"""
Naukri Auto-Apply Agent
-----------------------
Uses your real Chrome browser so Naukri never detects a bot.

Flow:
1. Opens Naukri in Chrome
2. Waits for YOU to log in manually (one time)
3. Saves the session so you never need to log in again
4. Searches jobs matching your profile
5. Opens each job, clicks Apply, fills the form, submits
6. Logs every application to the tracker
"""

import json
import time
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
from rich.console import Console
from rich.prompt import Confirm, Prompt
from agent.application_tracker import add_application
from agent.ollama_client import ask

console = Console()

PROFILE_PATH    = Path(__file__).parent.parent / "profile.json"
SESSION_DIR     = Path(__file__).parent.parent / "data" / "naukri_session"
CHROME_PATH     = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def load_profile() -> dict:
    with open(PROFILE_PATH) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Step 1 — Login (one time, then session is saved)
# ---------------------------------------------------------------------------

def ensure_logged_in(page) -> bool:
    """
    Check if already logged in via saved session.
    If not, try auto-login with credentials from .env.
    If no credentials, pause and wait for manual login.
    """
    from dotenv import load_dotenv
    load_dotenv()

    page.goto("https://www.naukri.com/", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(3000)

    content = page.content()
    already_logged_in = (
        "my-naukri" in content.lower()
        or "naukri-mnjuser-name" in content.lower()
        or "logout" in content.lower()
    )

    if already_logged_in:
        console.print("[green]✅ Already logged into Naukri (saved session)[/green]")
        return True

    email    = os.getenv("NAUKRI_EMAIL", "")
    password = os.getenv("NAUKRI_PASSWORD", "")

    if email and password:
        console.print("[cyan]🔑 Auto-logging into Naukri...[/cyan]")
        return _auto_login(page, email, password)

    # No credentials — ask user to log in manually
    console.print("\n[yellow]⚠️  Not logged into Naukri.[/yellow]")
    console.print("[bold]Chrome is open. Please:[/bold]")
    console.print("  1. Log into Naukri in the Chrome window")
    console.print("  2. Wait until you see your profile/name")
    console.print("  3. Come back here and press [bold]Enter[/bold]")
    console.print("\n[dim]Tip: Add NAUKRI_EMAIL and NAUKRI_PASSWORD to .env to skip this step next time[/dim]\n")

    page.goto("https://www.naukri.com/nlogin/login", wait_until="domcontentloaded", timeout=30000)
    input("Press Enter after you have logged in → ")
    page.wait_for_timeout(2000)
    console.print("[green]✅ Login confirmed. Session saved for future runs.[/green]")
    return True


def _auto_login(page, email: str, password: str) -> bool:
    """Log in programmatically using email + password from .env."""
    try:
        page.goto("https://www.naukri.com/nlogin/login", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)

        # Fill email
        email_input = page.locator('input[placeholder*="Email"], input[type="text"]').first
        email_input.fill(email)
        page.wait_for_timeout(500)

        # Fill password
        pass_input = page.locator('input[type="password"]').first
        pass_input.fill(password)
        page.wait_for_timeout(500)

        # Click login button
        login_btn = page.locator('button[type="submit"], button:has-text("Login")').first
        login_btn.click()
        page.wait_for_timeout(5000)

        # Verify login worked
        content = page.content()
        if "logout" in content.lower() or "my-naukri" in content.lower():
            console.print("[green]✅ Logged in successfully![/green]")
            return True
        else:
            console.print("[yellow]⚠️  Auto-login may have failed — check the browser window[/yellow]")
            input("Press Enter to continue anyway → ")
            return True

    except Exception as e:
        console.print(f"[red]Auto-login error: {e}[/red]")
        console.print("[yellow]Please log in manually in the browser window[/yellow]")
        input("Press Enter after logging in → ")
        return True


# ---------------------------------------------------------------------------
# Step 2 — Search jobs
# ---------------------------------------------------------------------------

def search_naukri_jobs(page, keywords: str, location: str, experience: int, limit: int = 10) -> list[dict]:
    """Search Naukri and return job list from the live DOM."""
    from bs4 import BeautifulSoup
    import re

    slug_q = re.sub(r"[^a-z0-9]+", "-", keywords.lower()).strip("-")
    slug_l = re.sub(r"[^a-z0-9]+", "-", location.lower()).strip("-")
    url = f"https://www.naukri.com/{slug_q}-jobs-in-{slug_l}?experience={experience}&jobAge=7"

    console.print(f"\n🔍 Searching: [cyan]{url}[/cyan]")
    page.goto(url, wait_until="domcontentloaded", timeout=30000)

    # Wait for job cards
    try:
        page.wait_for_selector(".cust-job-tuple", timeout=15000)
    except PWTimeout:
        console.print("[red]No job cards found — try different keywords[/red]")
        return []
    page.wait_for_timeout(2000)

    soup = BeautifulSoup(page.content(), "lxml")
    cards = soup.find_all(class_="cust-job-tuple")
    console.print(f"   Found [bold]{len(cards)}[/bold] jobs")

    jobs = []
    for card in cards[:limit]:
        try:
            title_el   = card.find("a", class_="title")
            company_el = card.find(class_="comp-name")
            exp_el     = card.find(class_="exp")
            loc_el     = card.find(class_="loc")
            desc_el    = card.find(class_="job-desc")
            tags_ul    = card.find(class_="tags-gt")

            title   = title_el.get_text(strip=True) if title_el else ""
            url     = title_el.get("href", "") if title_el else ""
            company = company_el.get_text(strip=True) if company_el else ""
            exp     = exp_el.get_text(strip=True) if exp_el else ""
            loc     = loc_el.get_text(strip=True) if loc_el else ""
            desc    = desc_el.get_text(strip=True)[:500] if desc_el else ""
            tags    = [li.get_text(strip=True) for li in tags_ul.find_all("li")] if tags_ul else []

            if title and url:
                jobs.append({
                    "title":   title,
                    "company": company,
                    "url":     url,
                    "exp":     exp,
                    "location": loc,
                    "description": desc,
                    "tags":    tags,
                })
        except Exception:
            continue

    return jobs


# ---------------------------------------------------------------------------
# Step 3 — Score jobs with LLM
# ---------------------------------------------------------------------------

def score_jobs(jobs: list[dict]) -> list[dict]:
    """Use llama3.2 to score and rank jobs."""
    profile = load_profile()
    console.print(f"\n🤖 Scoring {len(jobs)} jobs with llama3.2...")

    for job in jobs:
        prompt = f"""
Score this Naukri job 1-10 for this candidate.

Candidate: {profile['current_title']}, {profile['years_experience']} yrs
Skills: {', '.join(profile['skills'][:15])}
Target: {', '.join(profile['target_roles'])}

Job: {job['title']} at {job['company']}
Location: {job['location']} | Exp: {job['exp']}
Tags: {', '.join(job['tags'])}
Desc: {job['description'][:300]}

Reply ONLY in JSON: {{"score": <1-10>, "reason": "<one sentence>", "match": "<Strong|Medium|Weak>"}}
"""
        try:
            raw   = ask(prompt)
            start = raw.find("{")
            end   = raw.rfind("}") + 1
            job.update(json.loads(raw[start:end]))
        except Exception:
            job.update({"score": 0, "reason": "Could not score", "match": "Unknown"})

    jobs.sort(key=lambda x: x.get("score", 0), reverse=True)
    return jobs


# ---------------------------------------------------------------------------
# Step 4 — Apply to a single job
# ---------------------------------------------------------------------------

def apply_to_job(page, job: dict, profile: dict) -> bool:
    """
    Open the job page, click Apply, handle the apply form, and submit.
    Returns True if applied successfully.
    """
    console.print(f"\n📋 Opening: [bold]{job['title']}[/bold] @ {job['company']}")
    page.goto(job["url"], wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(4000)

    # --- Click Apply via JavaScript (button may be below sticky header) ---
    clicked = page.evaluate("""() => {
        const btn = document.querySelector('button.apply-button')
                 || document.getElementById('apply-button');
        if (!btn) return false;
        btn.scrollIntoView({ block: 'center' });
        btn.click();
        return true;
    }""")

    if not clicked:
        console.print("   [red]Apply button not found — skipping[/red]")
        return False

    page.wait_for_timeout(4000)

    # --- Check if login modal appeared ---
    login_modal = page.locator('input[placeholder*="Mobile"], input[type="tel"]')
    if login_modal.count() > 0 and login_modal.first.is_visible():
        console.print("   [yellow]Login required — please log in in the browser window[/yellow]")
        input("   Press Enter after logging in → ")
        page.wait_for_timeout(3000)
        # Click Apply again after login
        page.evaluate("""() => {
            const btn = document.querySelector('button.apply-button')
                     || document.getElementById('apply-button');
            if (btn) { btn.scrollIntoView({ block: 'center' }); btn.click(); }
        }""")
        page.wait_for_timeout(4000)

    # --- Check what apply form appeared ---
    page_url = page.url

    # Case 1: Redirected to external company site
    if "naukri.com" not in page_url:
        console.print(f"   [cyan]External apply site: {page_url[:60]}[/cyan]")
        console.print("   [yellow]⚠️  External site — please apply manually in the browser[/yellow]")
        input("   Press Enter when done (or skip) → ")
        return False

    # Case 2: Naukri apply form appeared (modal or new page)
    # Check for common apply form fields
    questionnaire = page.locator('[class*="questionnaire"], [class*="apply-form"], [class*="chatbot"]')
    if questionnaire.count() > 0:
        console.print("   [cyan]Apply form/questionnaire detected — filling...[/cyan]")
        _fill_apply_form(page, profile)

    # Case 3: Already Applied badge
    already = page.locator('[class*="already-applied"], button:has-text("Applied")')
    if already.count() > 0:
        console.print("   [yellow]Already applied to this job[/yellow]")
        return False

    # Case 4: Simple one-click apply — look for confirm/submit button
    submit_btn = page.locator(
        'button:has-text("Submit"), button:has-text("Apply Now"), '
        'button:has-text("Confirm"), button:has-text("Send Application")'
    ).first
    if submit_btn.count() > 0 and submit_btn.is_visible():
        submit_btn.click()
        page.wait_for_timeout(3000)
        console.print("   [green]✅ Application submitted![/green]")
        return True

    # If we got here, application likely submitted (Naukri 1-click apply)
    success_indicator = page.locator(
        '[class*="success"], [class*="applied"], :has-text("successfully applied")'
    )
    if success_indicator.count() > 0:
        console.print("   [green]✅ Applied successfully![/green]")
        return True

    console.print("   [green]✅ Apply clicked — check the browser to confirm[/green]")
    return True


def _fill_apply_form(page, profile: dict):
    """Fill standard Naukri apply form fields."""
    # Experience field
    exp_input = page.locator('input[placeholder*="experience" i], input[name*="experience" i]').first
    if exp_input.count() > 0 and exp_input.is_visible():
        exp_input.fill(str(profile.get("years_experience", 5)))

    # Current CTC
    ctc_input = page.locator('input[placeholder*="current ctc" i], input[placeholder*="CTC" i]').first
    if ctc_input.count() > 0 and ctc_input.is_visible():
        ctc_input.fill("2500000")   # 25 LPA in rupees

    # Notice period
    notice_input = page.locator('input[placeholder*="notice" i]').first
    if notice_input.count() > 0 and notice_input.is_visible():
        notice_input.fill("30")     # 30 days

    # City / location
    city_input = page.locator('input[placeholder*="city" i], input[placeholder*="location" i]').first
    if city_input.count() > 0 and city_input.is_visible():
        city_input.fill(profile.get("location", "Faridabad, India"))

    page.wait_for_timeout(1000)


# ---------------------------------------------------------------------------
# Main Auto-Apply Pipeline
# ---------------------------------------------------------------------------

def run_naukri_autoapply(
    keywords:   str  = None,
    location:   str  = None,
    limit:      int  = 10,
    min_score:  int  = 6,
    auto_confirm: bool = False,
):
    """
    Full pipeline:
      1. Open Chrome → login
      2. Search jobs
      3. Score with LLM
      4. Show you the list
      5. Apply to approved jobs
      6. Log everything to tracker
    """
    profile  = load_profile()
    SESSION_DIR.mkdir(parents=True, exist_ok=True)

    if not keywords:
        keywords = profile["target_roles"][0]
    if not location:
        locs = profile["job_preferences"].get("india_locations", ["bangalore"])
        location = locs[0]

    experience = profile.get("years_experience", 5)

    console.print(f"\n[bold cyan]🚀 Naukri Auto-Apply[/bold cyan]")
    console.print(f"   Role: [bold]{keywords}[/bold]")
    console.print(f"   Location: [bold]{location}[/bold]")
    console.print(f"   Min score to apply: [bold]{min_score}/10[/bold]\n")

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(SESSION_DIR),
            executable_path=CHROME_PATH,
            headless=False,
            args=["--start-maximized"],
            no_viewport=True,
        )
        page = browser.new_page()

        # Step 1: Login
        ensure_logged_in(page)

        # Step 2: Search
        jobs = search_naukri_jobs(page, keywords, location, experience, limit=limit)
        if not jobs:
            console.print("[red]No jobs found. Try different keywords.[/red]")
            browser.close()
            return

        # Step 3: Score
        jobs = score_jobs(jobs)

        # Step 4: Show list
        console.print(f"\n[bold]📊 Job Rankings:[/bold]")
        for i, job in enumerate(jobs, 1):
            score = job.get("score", 0)
            match = job.get("match", "")
            reason = job.get("reason", "")
            color = "green" if score >= 7 else "yellow" if score >= 5 else "red"
            console.print(
                f"  [{i}] [{color}]{score}/10[/{color}] {job['title']} @ {job['company']}"
                f"\n       {reason}"
                f"\n       [dim]{job.get('exp','')} | {job.get('location','')}[/dim]"
            )

        # Step 5: Apply
        good_jobs = [j for j in jobs if j.get("score", 0) >= min_score]
        console.print(f"\n[bold]{len(good_jobs)} jobs meet score ≥ {min_score}[/bold]")

        if not good_jobs:
            console.print("[yellow]No jobs above minimum score. Lower min_score or change keywords.[/yellow]")
            browser.close()
            return

        applied_count = 0
        for job in good_jobs:
            console.print(f"\n{'─'*55}")
            console.print(f"[bold]{job['title']}[/bold] @ {job['company']}")
            console.print(f"Score: {job.get('score')}/10 | {job.get('reason','')}")
            console.print(f"URL: [dim]{job['url'][:70]}[/dim]")

            # Ask for confirmation unless auto mode
            if auto_confirm:
                do_apply = True
            else:
                do_apply = Confirm.ask("Apply to this job?", default=True)

            if not do_apply:
                console.print("   [dim]Skipped[/dim]")
                continue

            success = apply_to_job(page, job, profile)

            if success:
                add_application(
                    company=job["company"],
                    role=job["title"],
                    url=job["url"],
                    notes=f"Auto-applied via agent | Score: {job.get('score')}/10 | {job.get('reason','')}"
                )
                applied_count += 1
                time.sleep(3)   # polite delay between applications

        console.print(f"\n[bold green]✅ Done! Applied to {applied_count} job(s)[/bold green]")
        console.print("   All applications logged to tracker. Run [bold]./run.sh[/bold] → Tracker to view.\n")

        input("Press Enter to close the browser → ")
        browser.close()
