#!/usr/bin/env python3
"""
Personal Job Agent — powered by Ollama (llama3.2, runs fully offline)
----------------------------------------------------------------------
Usage:
  python main.py                    → interactive menu
  python main.py search             → find jobs
  python main.py naukri             → auto-apply on Naukri
  python main.py tailor             → tailor resume + cover letter
  python main.py track              → view application tracker
  python main.py interview          → interview prep
  python main.py email              → draft emails
"""

import sys
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, IntPrompt

console = Console()


def banner():
    console.print(Panel.fit(
        "[bold cyan]🤖 Personal Job Agent[/bold cyan]\n"
        "[dim]Powered by Ollama · llama3.2 · 100% offline & free[/dim]",
        border_style="cyan"
    ))


def _print_jobs(jobs: list[dict]):
    if not jobs:
        console.print("[yellow]No jobs found.[/yellow]")
        return
    console.print(f"\n[bold green]Top {len(jobs)} matching jobs:[/bold green]\n")
    for i, job in enumerate(jobs, 1):
        score = job.get("score", "?")
        match = job.get("match", "")
        reason = job.get("reason", "")
        source = job.get("source", "")
        badge = {"linkedin": "🔗", "naukri": "🇮🇳", "web": "🌐"}.get(source, "")
        console.print(f"[bold]{i}. {badge} {job['title']}[/bold] @ [cyan]{job.get('company', '')}[/cyan]")
        console.print(f"   Score: [yellow]{score}/10[/yellow] ({match})  {reason}")
        if job.get("salary"):
            console.print(f"   💰 {job['salary']}")
        console.print(f"   [dim]{job.get('url', '')}[/dim]\n")


def menu_search():
    console.print("\n[bold]🔍 Job Search[/bold]")
    source = Prompt.ask(
        "Search source",
        choices=["web", "linkedin", "naukri", "all"],
        default="all",
    )
    top_n = IntPrompt.ask("How many top results to show", default=5)

    if source in ("web", "all"):
        from agent.job_search import find_jobs
        query = Prompt.ask("Custom web search query (or Enter for auto)", default="")
        console.print("\n[bold cyan]── Web Results ──[/bold cyan]")
        jobs = find_jobs(query or None, top_n=top_n)
        for j in jobs:
            j["source"] = "web"
        _print_jobs(jobs)

    if source in ("linkedin", "all"):
        from agent.linkedin_scraper import find_linkedin_jobs
        keywords = Prompt.ask("LinkedIn keywords (or Enter for auto)", default="")
        console.print("\n[bold cyan]── LinkedIn Results ──[/bold cyan]")
        jobs = find_linkedin_jobs(
            keywords=keywords or None,
            limit=15,
            top_n=top_n,
        )
        _print_jobs(jobs)

    if source in ("naukri", "all"):
        from agent.naukri_scraper import find_naukri_jobs
        console.print("\n[bold cyan]── Naukri Results ──[/bold cyan]")
        jobs = find_naukri_jobs(top_n=top_n)
        _print_jobs(jobs)


def menu_naukri_apply():
    from agent.naukri_apply import run_naukri_autoapply
    import json
    from pathlib import Path

    profile = json.load(open(Path(__file__).parent / "profile.json"))
    console.print("\n[bold]🇮🇳 Naukri Auto-Apply[/bold]")
    console.print("[dim]Opens your Chrome browser — you log in once, then the agent applies for you[/dim]\n")

    keywords = Prompt.ask(
        "Role to search",
        default=profile["target_roles"][0]
    )
    india_locs = profile["job_preferences"].get("india_locations", ["bangalore"])
    location = Prompt.ask(
        "Location",
        default=india_locs[0]
    )
    limit    = IntPrompt.ask("How many jobs to scan", default=10)
    min_score = IntPrompt.ask("Minimum LLM score to apply (1-10)", default=6)
    auto     = Prompt.ask(
        "Auto-apply without asking per job?",
        choices=["yes", "no"],
        default="no"
    )

    run_naukri_autoapply(
        keywords=keywords,
        location=location,
        limit=limit,
        min_score=min_score,
        auto_confirm=(auto == "yes"),
    )


def menu_tailor():
    from agent.resume_tailor import tailor_resume, write_cover_letter
    console.print("\n[bold]✍️  Resume & Cover Letter Tailor[/bold]")
    job_title = Prompt.ask("Job title")
    company = Prompt.ask("Company name")
    console.print("Paste the job description (press Enter twice when done):")
    lines = []
    while True:
        line = input()
        if line == "" and lines and lines[-1] == "":
            break
        lines.append(line)
    jd = "\n".join(lines).strip()

    choice = Prompt.ask("Generate", choices=["resume", "cover", "both"], default="both")
    if choice in ("resume", "both"):
        result = tailor_resume(job_title, company, jd)
        console.print("\n[bold green]--- Tailored Resume ---[/bold green]")
        console.print(result)
    if choice in ("cover", "both"):
        result = write_cover_letter(job_title, company, jd)
        console.print("\n[bold green]--- Cover Letter ---[/bold green]")
        console.print(result)


def menu_track():
    from agent.application_tracker import show_tracker, add_application, update_status, get_summary
    console.print("\n[bold]📋 Application Tracker[/bold]")
    action = Prompt.ask("Action", choices=["view", "add", "update", "summary"], default="view")

    if action == "view":
        show_tracker()
    elif action == "summary":
        console.print(get_summary())
    elif action == "add":
        company = Prompt.ask("Company")
        role = Prompt.ask("Role")
        url = Prompt.ask("Job URL (optional)", default="")
        notes = Prompt.ask("Notes (optional)", default="")
        add_application(company, role, url, notes)
    elif action == "update":
        company = Prompt.ask("Company name")
        status = Prompt.ask("New status", choices=["applied", "phone_screen", "interview", "offer", "rejected", "withdrawn"])
        notes = Prompt.ask("Notes (optional)", default="")
        update_status(company, status, notes)


def menu_interview():
    from agent.interview_prep import generate_questions, mock_interview, research_company
    console.print("\n[bold]🎯 Interview Prep[/bold]")
    action = Prompt.ask("Action", choices=["questions", "mock", "research"], default="questions")
    job_title = Prompt.ask("Job title")
    company = Prompt.ask("Company")

    if action == "questions":
        jd = Prompt.ask("Job description snippet (optional)", default="")
        num = IntPrompt.ask("Number of questions", default=10)
        result = generate_questions(job_title, company, jd, num)
        console.print("\n" + result)
    elif action == "mock":
        mock_interview(job_title, company)
    elif action == "research":
        result = research_company(company, job_title)
        console.print("\n" + result)


def menu_email():
    from agent.email_writer import follow_up_email, thank_you_email, recruiter_outreach, negotiate_offer
    console.print("\n[bold]📧 Email Writer[/bold]")
    email_type = Prompt.ask(
        "Email type",
        choices=["followup", "thankyou", "outreach", "negotiate"],
        default="followup"
    )

    if email_type == "followup":
        company = Prompt.ask("Company")
        role = Prompt.ask("Role")
        days = IntPrompt.ask("Days since you applied", default=7)
        result = follow_up_email(company, role, days)
    elif email_type == "thankyou":
        interviewer = Prompt.ask("Interviewer name")
        company = Prompt.ask("Company")
        role = Prompt.ask("Role")
        highlights = Prompt.ask("Topics discussed in interview (optional)", default="")
        result = thank_you_email(interviewer, company, role, highlights)
    elif email_type == "outreach":
        recruiter = Prompt.ask("Recruiter name")
        company = Prompt.ask("Company")
        role = Prompt.ask("Role")
        result = recruiter_outreach(recruiter, company, role)
    elif email_type == "negotiate":
        company = Prompt.ask("Company")
        role = Prompt.ask("Role")
        offered = IntPrompt.ask("Offered salary ($)")
        target = IntPrompt.ask("Your target salary ($)")
        result = negotiate_offer(company, role, offered, target)

    console.print("\n[bold green]--- Generated Email ---[/bold green]")
    console.print(result)


MENU_MAP = {
    "1": ("🔍 Search Jobs (Web + LinkedIn + Shine)", menu_search),
    "2": ("🇮🇳 Naukri Auto-Apply (opens Chrome)", menu_naukri_apply),
    "3": ("✍️  Tailor Resume & Cover Letter", menu_tailor),
    "4": ("📋 Application Tracker", menu_track),
    "5": ("🎯 Interview Prep", menu_interview),
    "6": ("📧 Email Writer", menu_email),
    "7": ("🚪 Exit", None),
}


def interactive_menu():
    banner()
    while True:
        console.print("\n[bold]What do you want to do?[/bold]")
        for key, (label, _) in MENU_MAP.items():
            console.print(f"  [{key}] {label}")

        choice = Prompt.ask("\nChoice", choices=list(MENU_MAP.keys()))
        label, fn = MENU_MAP[choice]

        if fn is None:
            console.print("[dim]Goodbye![/dim]")
            break
        try:
            fn()
        except KeyboardInterrupt:
            console.print("\n[dim]Cancelled.[/dim]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")


def main():
    args = sys.argv[1:]
    if not args:
        interactive_menu()
        return

    cmd = args[0].lower()
    cmd_map = {
        "search":   menu_search,
        "naukri":   menu_naukri_apply,
        "tailor":   menu_tailor,
        "track":    menu_track,
        "interview":menu_interview,
        "email":    menu_email,
    }
    if cmd in cmd_map:
        banner()
        cmd_map[cmd]()
    else:
        console.print(f"[red]Unknown command: {cmd}[/red]")
        console.print(f"Available: {', '.join(cmd_map.keys())}")


if __name__ == "__main__":
    main()
