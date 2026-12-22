"""
FastAPI backend for the Job Agent UI.
Run with:  python server.py
Opens:     http://localhost:8000
"""

import json
import asyncio
import sys
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import StreamingResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List

# ── Add project root to path ──────────────────────────
sys.path.insert(0, str(Path(__file__).parent))

app = FastAPI(title="Job Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files
app.mount("/static", StaticFiles(directory="ui/static"), name="static")


# ── Root — serve the UI ───────────────────────────────
@app.get("/")
def root():
    return FileResponse("ui/static/index.html")


@app.get("/api/linkedin/status")
def linkedin_status():
    return {"connected": True, "profile": "public (no login needed)"}


@app.post("/api/linkedin/setup")
async def linkedin_setup(payload: dict):
    li_at = payload.get("li_at", "").strip()
    if not li_at or len(li_at) < 20:
        return {"ok": False, "error": "Invalid li_at cookie value"}
    try:
        loop = asyncio.get_event_loop()
        ok = await loop.run_in_executor(None, _inject_linkedin_cookie, li_at)
        return {"ok": ok}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/api/settings/naukri")
def save_naukri_creds(payload: dict):
    email    = payload.get("email", "")
    password = payload.get("password", "")
    env_path = Path(__file__).parent / ".env"
    lines = env_path.read_text().splitlines() if env_path.exists() else []
    new_lines = []
    email_set = pass_set = False
    for line in lines:
        if line.startswith("NAUKRI_EMAIL="):
            new_lines.append(f"NAUKRI_EMAIL={email}"); email_set = True
        elif line.startswith("NAUKRI_PASSWORD="):
            new_lines.append(f"NAUKRI_PASSWORD={password}"); pass_set = True
        else:
            new_lines.append(line)
    if not email_set:    new_lines.append(f"NAUKRI_EMAIL={email}")
    if not pass_set:     new_lines.append(f"NAUKRI_PASSWORD={password}")
    env_path.write_text("\n".join(new_lines) + "\n")
    return {"ok": True}


@app.get("/api/profile")
def get_profile():
    with open(Path(__file__).parent / "profile.json") as f:
        return json.load(f)


# ══════════════════════════════════════════════════════
#  Models
# ══════════════════════════════════════════════════════
class NaukriSearchRequest(BaseModel):
    keywords: str = "Senior Full-Stack Developer"
    location: str = "bangalore"
    limit: int = 10
    min_score: int = 6

class NaukriApplyRequest(BaseModel):
    jobs: list

class SearchRequest(BaseModel):
    source: str = "all"
    query: Optional[str] = None
    top_n: int = 5

class TailorRequest(BaseModel):
    title: str
    company: str
    jd: Optional[str] = ""
    type: str = "both"   # resume | cover | both

class InterviewRequest(BaseModel):
    action: str = "questions"
    title: str = ""
    company: str = ""
    jd: Optional[str] = ""
    num: int = 10

class EmailRequest(BaseModel):
    type: str
    company: Optional[str] = ""
    role: Optional[str] = ""
    days: Optional[str] = "7"
    interviewer: Optional[str] = ""
    highlights: Optional[str] = ""
    recruiter: Optional[str] = ""
    offered: Optional[str] = ""
    target: Optional[str] = ""

class TrackerAddRequest(BaseModel):
    company: str
    role: str
    url: Optional[str] = ""
    notes: Optional[str] = ""

class TrackerUpdateRequest(BaseModel):
    company: str
    status: str
    notes: Optional[str] = ""


# ══════════════════════════════════════════════════════
#  NAUKRI — Search (runs in thread to not block event loop)
# ══════════════════════════════════════════════════════
@app.post("/api/naukri/search")
async def naukri_search(req: NaukriSearchRequest):
    try:
        loop = asyncio.get_event_loop()
        jobs = await loop.run_in_executor(None, _run_naukri_search, req)
        return {"jobs": jobs}
    except Exception as e:
        return {"error": str(e), "jobs": []}


def _run_naukri_search(req: NaukriSearchRequest) -> list:
    from agent.naukri_apply import search_naukri_jobs, score_jobs, ensure_logged_in
    from playwright.sync_api import sync_playwright

    PROFILE_PATH = Path(__file__).parent / "profile.json"
    SESSION_DIR  = Path(__file__).parent / "data" / "naukri_session"
    SESSION_DIR.mkdir(parents=True, exist_ok=True)

    with open(PROFILE_PATH) as f:
        profile = json.load(f)

    experience = profile.get("years_experience", 5)

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(SESSION_DIR),
            executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            headless=False,
            args=["--start-maximized"],
            no_viewport=True,
        )
        page = browser.new_page()
        ensure_logged_in(page)
        jobs = search_naukri_jobs(page, req.keywords, req.location, experience, limit=req.limit)
        browser.close()

    if jobs:
        jobs = score_jobs(jobs)

    return jobs


# ══════════════════════════════════════════════════════
#  NAUKRI — Apply (streaming response so UI gets live updates)
# ══════════════════════════════════════════════════════
@app.post("/api/naukri/apply")
async def naukri_apply(req: NaukriApplyRequest):
    async def stream():
        loop = asyncio.get_event_loop()
        queue = asyncio.Queue()

        def run_apply():
            from agent.naukri_apply import apply_to_job, ensure_logged_in
            from agent.application_tracker import add_application
            from playwright.sync_api import sync_playwright
            import time

            SESSION_DIR = Path(__file__).parent / "data" / "naukri_session"
            PROFILE_PATH = Path(__file__).parent / "profile.json"

            with open(PROFILE_PATH) as f:
                profile = json.load(f)

            def log(msg, type_="info"):
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    json.dumps({"msg": msg, "type": type_}) + "\n"
                )

            with sync_playwright() as p:
                browser = p.chromium.launch_persistent_context(
                    user_data_dir=str(SESSION_DIR),
                    executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                    headless=False,
                    args=["--start-maximized"],
                    no_viewport=True,
                )
                page = browser.new_page()
                ensure_logged_in(page)

                applied = 0
                for job in req.jobs:
                    log(f"Opening: {job['title']} @ {job.get('company','')}", "info")
                    try:
                        success = apply_to_job(page, job, profile)
                        if success:
                            add_application(
                                company=job.get("company", ""),
                                role=job["title"],
                                url=job.get("url", ""),
                                notes=f"Auto-applied via UI | Score: {job.get('score','?')}/10"
                            )
                            log(f"✅ Applied: {job['title']} @ {job.get('company','')}", "success")
                            applied += 1
                        else:
                            log(f"⚠️  Skipped: {job['title']}", "warn")
                        time.sleep(3)
                    except Exception as e:
                        log(f"Error on {job['title']}: {e}", "error")

                browser.close()
                log(f"Done! Applied to {applied}/{len(req.jobs)} jobs.", "success")

            loop.call_soon_threadsafe(queue.put_nowait, None)  # sentinel

        import threading
        threading.Thread(target=run_apply, daemon=True).start()

        while True:
            item = await queue.get()
            if item is None:
                break
            yield item

    return StreamingResponse(stream(), media_type="text/plain")


# ══════════════════════════════════════════════════════
#  JOB SEARCH
# ══════════════════════════════════════════════════════
@app.post("/api/search")
async def search_jobs(req: SearchRequest):
    try:
        loop = asyncio.get_event_loop()
        jobs = await loop.run_in_executor(None, _run_search, req)
        return {"jobs": jobs}
    except Exception as e:
        return {"error": str(e), "jobs": []}


def _run_search(req: SearchRequest) -> list:
    all_jobs = []

    if req.source in ("web", "all"):
        from agent.job_search import find_jobs
        jobs = find_jobs(req.query or None, top_n=req.top_n)
        for j in jobs:
            j["source"] = "web"
        all_jobs.extend(jobs)

    if req.source in ("linkedin", "all"):
        from agent.linkedin_scraper import find_linkedin_jobs
        jobs = find_linkedin_jobs(keywords=req.query or None, top_n=req.top_n)
        all_jobs.extend(jobs)

    if req.source in ("naukri", "all"):
        from agent.naukri_scraper import find_naukri_jobs
        jobs = find_naukri_jobs(top_n=req.top_n)
        all_jobs.extend(jobs)

    all_jobs.sort(key=lambda x: x.get("score", 0), reverse=True)
    return all_jobs[:req.top_n * 2]


# ══════════════════════════════════════════════════════
#  RESUME TAILOR
# ══════════════════════════════════════════════════════
@app.post("/api/tailor")
async def tailor(req: TailorRequest):
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _run_tailor, req)
        return result
    except Exception as e:
        return {"error": str(e)}


def _run_tailor(req: TailorRequest) -> dict:
    from agent.resume_tailor import tailor_resume, write_cover_letter
    result = {}
    if req.type in ("resume", "both"):
        result["resume"] = tailor_resume(req.title, req.company, req.jd or "")
    if req.type in ("cover", "both"):
        result["cover"] = write_cover_letter(req.title, req.company, req.jd or "")
    return result


# ══════════════════════════════════════════════════════
#  INTERVIEW PREP
# ══════════════════════════════════════════════════════
@app.post("/api/interview")
async def interview(req: InterviewRequest):
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _run_interview, req)
        return {"result": result}
    except Exception as e:
        return {"error": str(e)}


def _run_interview(req: InterviewRequest) -> str:
    from agent.interview_prep import generate_questions, research_company
    if req.action == "questions":
        return generate_questions(req.title, req.company, req.jd or "", req.num)
    elif req.action == "research":
        return research_company(req.company, req.title)
    return ""


# ══════════════════════════════════════════════════════
#  EMAIL WRITER
# ══════════════════════════════════════════════════════
@app.post("/api/email")
async def email(req: EmailRequest):
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _run_email, req)
        return {"result": result}
    except Exception as e:
        return {"error": str(e)}


def _run_email(req: EmailRequest) -> str:
    from agent.email_writer import (
        follow_up_email, thank_you_email,
        recruiter_outreach, negotiate_offer
    )
    if req.type == "followup":
        return follow_up_email(req.company, req.role, int(req.days or 7))
    elif req.type == "thankyou":
        return thank_you_email(req.interviewer or "", req.company, req.role, req.highlights or "")
    elif req.type == "outreach":
        return recruiter_outreach(req.recruiter or "", req.company, req.role)
    elif req.type == "negotiate":
        return negotiate_offer(req.company, req.role, int(req.offered or 0), int(req.target or 0))
    return ""


# ══════════════════════════════════════════════════════
#  TRACKER
# ══════════════════════════════════════════════════════
@app.get("/api/tracker")
def get_tracker():
    from agent.application_tracker import load_tracker
    return {"applications": load_tracker()}


@app.post("/api/tracker/add")
def tracker_add(req: TrackerAddRequest):
    from agent.application_tracker import add_application
    app_entry = add_application(req.company, req.role, req.url or "", req.notes or "")
    return {"ok": True, "entry": app_entry}


@app.post("/api/tracker/update")
def tracker_update(req: TrackerUpdateRequest):
    from agent.application_tracker import update_status
    update_status(req.company, req.status, req.notes or "")
    return {"ok": True}


# ══════════════════════════════════════════════════════
#  Start
# ══════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    import webbrowser
    import threading

    print("\n🤖 Job Agent UI starting...")
    print("   Opening http://localhost:8000\n")

    # Open browser after short delay
    threading.Timer(1.5, lambda: webbrowser.open("http://localhost:8000")).start()

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
