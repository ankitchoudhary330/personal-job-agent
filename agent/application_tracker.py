"""
Application tracker — stores and displays job application status in a local JSON file.
"""

import json
from pathlib import Path
from datetime import datetime
from rich.table import Table
from rich.console import Console

TRACKER_PATH = Path(__file__).parent.parent / "data" / "applications" / "tracker.json"
TRACKER_PATH.parent.mkdir(parents=True, exist_ok=True)

console = Console()

STATUSES = ["applied", "phone_screen", "interview", "offer", "rejected", "withdrawn"]


def load_tracker() -> list[dict]:
    if TRACKER_PATH.exists():
        with open(TRACKER_PATH) as f:
            return json.load(f)
    return []


def save_tracker(apps: list[dict]):
    with open(TRACKER_PATH, "w") as f:
        json.dump(apps, f, indent=2)


def add_application(company: str, role: str, url: str = "", notes: str = "") -> dict:
    """Log a new job application."""
    apps = load_tracker()
    entry = {
        "id": len(apps) + 1,
        "company": company,
        "role": role,
        "url": url,
        "status": "applied",
        "applied_date": datetime.now().strftime("%Y-%m-%d"),
        "last_updated": datetime.now().strftime("%Y-%m-%d"),
        "notes": notes,
    }
    apps.append(entry)
    save_tracker(apps)
    print(f"✅ Logged: {role} at {company}")
    return entry


def update_status(company: str, new_status: str, notes: str = ""):
    """Update the status of an application by company name."""
    if new_status not in STATUSES:
        print(f"❌ Invalid status. Choose from: {', '.join(STATUSES)}")
        return

    apps = load_tracker()
    for app in apps:
        if app["company"].lower() == company.lower():
            app["status"] = new_status
            app["last_updated"] = datetime.now().strftime("%Y-%m-%d")
            if notes:
                app["notes"] = notes
            save_tracker(apps)
            print(f"✅ Updated {company}: {new_status}")
            return
    print(f"❌ No application found for '{company}'")


def show_tracker():
    """Display all applications in a formatted table."""
    apps = load_tracker()
    if not apps:
        print("No applications tracked yet.")
        return

    table = Table(title="📋 Job Application Tracker", show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Company", style="bold cyan")
    table.add_column("Role", style="green")
    table.add_column("Status", style="yellow")
    table.add_column("Applied", style="dim")
    table.add_column("Updated", style="dim")
    table.add_column("Notes")

    status_colors = {
        "applied": "blue",
        "phone_screen": "cyan",
        "interview": "yellow",
        "offer": "bold green",
        "rejected": "red",
        "withdrawn": "dim",
    }

    for app in apps:
        color = status_colors.get(app["status"], "white")
        table.add_row(
            str(app["id"]),
            app["company"],
            app["role"],
            f"[{color}]{app['status']}[/{color}]",
            app["applied_date"],
            app["last_updated"],
            app.get("notes", ""),
        )

    console.print(table)


def get_summary() -> str:
    """Return a text summary of application stats."""
    apps = load_tracker()
    if not apps:
        return "No applications tracked yet."

    from collections import Counter
    counts = Counter(a["status"] for a in apps)
    lines = [f"Total applications: {len(apps)}"]
    for status in STATUSES:
        if counts[status]:
            lines.append(f"  {status}: {counts[status]}")
    return "\n".join(lines)
