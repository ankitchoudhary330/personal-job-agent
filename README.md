# 🤖 Personal Job Agent

An AI-powered personal agent for job searching and applications — built with **Ollama (llama3.2)**, runs **100% offline and free**.

Searches LinkedIn and Naukri, scores jobs against your profile, tailors resumes, writes emails, preps interviews, and auto-applies — all from a clean web UI.

---

## Features

| Feature | Description |
|---|---|
| 🔍 **Job Search** | Searches LinkedIn (public, no login) + Naukri/Shine + DuckDuckGo |
| 🤖 **LLM Scoring** | llama3.2 scores every job 1–10 against your profile |
| ✍️ **Resume Tailor** | Rewrites your resume for a specific job description |
| 📝 **Cover Letter** | Generates personalized cover letters |
| 🇮🇳 **Naukri Auto-Apply** | Opens Chrome, logs in, clicks Apply on selected jobs |
| 📋 **Application Tracker** | Tracks every application with status (applied → offer) |
| 🎯 **Interview Prep** | Generates role-specific questions + mock interview |
| 📧 **Email Writer** | Follow-ups, thank-yous, recruiter outreach, salary negotiation |

---

## Stack

- **LLM**: Ollama + llama3.2 (local, free, offline)
- **Backend**: Python + FastAPI
- **UI**: Vanilla HTML/CSS/JS (no framework needed)
- **Scraping**: requests + BeautifulSoup (LinkedIn public API, Shine.com)
- **Browser Automation**: Playwright + real Chrome (Naukri apply)

---

## Setup

### 1. Install Ollama and pull the model

```bash
# Install Ollama from https://ollama.com
ollama pull llama3.2
```

### 2. Clone and set up

```bash
git clone https://github.com/ankitchoudhary330/personal-job-agent.git
cd personal-job-agent

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

### 3. Create your profile

```bash
cp profile.example.json profile.json
# Edit profile.json with your name, skills, target roles, etc.
```

### 4. Set up environment (optional)

```bash
cp .env.example .env
# Add Naukri credentials if you want auto-apply
```

---

## Run

### Web UI (recommended)

```bash
./ui.sh
# Opens http://localhost:8000
```

### Terminal CLI

```bash
./run.sh
```

---

## UI Overview

```
Sidebar                   Main Panel
─────────────────────     ─────────────────────────────────────
🇮🇳 Naukri Apply    →    Role dropdown + Location dropdown
🔍 Job Search        →    Source (LinkedIn/Naukri/Web) + Role
✍️  Resume Tailor    →    Paste JD → get tailored resume + cover letter
📋 Tracker           →    Table of all applications + status updates
🎯 Interview Prep    →    Questions + company research
📧 Email Writer      →    Follow-up / thank-you / negotiate
⚙️  Settings         →    Connect LinkedIn (paste li_at cookie)
```

---

## LinkedIn — No Login Required

LinkedIn search works out of the box using the **public guest search page** — no account, no cookies, no API key.

Just go to Job Search → Source: LinkedIn → pick a role → Search.

---

## Naukri Auto-Apply Flow

1. Click **Naukri Auto-Apply** in the sidebar
2. Select role and location
3. Click **Search Jobs** — agent scores all results
4. Select the jobs you want to apply to
5. Click **Apply to Selected** — Chrome opens
6. Log into Naukri when prompted (session saved after first time)
7. Agent clicks Apply on each job automatically
8. All applications logged to the Tracker

---

## Project Structure

```
personal-job-agent/
├── profile.json            ← Your profile (gitignored — use profile.example.json)
├── profile.example.json    ← Template — copy to profile.json and fill in
├── .env.example            ← Env template — copy to .env
├── main.py                 ← Terminal CLI entry point
├── server.py               ← FastAPI backend for the UI
├── run.sh                  ← Launch CLI
├── ui.sh                   ← Launch web UI
├── setup_linkedin.py       ← One-time LinkedIn cookie setup helper
├── agent/
│   ├── ollama_client.py    ← llama3.2 wrapper (all LLM calls go here)
│   ├── job_search.py       ← DuckDuckGo web search + LLM scoring
│   ├── linkedin_scraper.py ← LinkedIn public search (no login)
│   ├── naukri_scraper.py   ← Naukri/Shine scraper
│   ├── naukri_apply.py     ← Naukri auto-apply via Playwright + Chrome
│   ├── resume_tailor.py    ← Resume + cover letter tailoring
│   ├── application_tracker.py ← JSON-based application tracker
│   ├── interview_prep.py   ← Interview questions + mock interview
│   └── email_writer.py     ← Email drafts
├── ui/
│   └── static/
│       └── index.html      ← Full web UI (single file)
└── data/
    ├── applications/       ← tracker.json (gitignored)
    ├── resumes/            ← Tailored resumes saved here (gitignored)
    └── cover_letters/      ← Cover letters saved here (gitignored)
```

---

## Requirements

- Python 3.11+
- Ollama installed with `llama3.2` pulled
- Google Chrome installed (for Naukri auto-apply only)
- macOS / Linux

---

## Notes

- `profile.json` and `.env` are in `.gitignore` — your personal data never gets committed
- All LLM calls are local — nothing leaves your machine
- Naukri auto-apply opens a real Chrome window so the site never detects automation
