"""
LinkedIn One-Time Setup
-----------------------
Copies your li_at cookie from your existing Chrome browser into the
lijs profile so linkedin-jobs-scraper can use it without opening
a new login window.

Run once:  python setup_linkedin.py
"""

import sys
import json
import pathlib
from playwright.sync_api import sync_playwright

LIJS_PROFILE = pathlib.Path.home() / ".lijs" / "chrome-profile"
CHROME_PATH  = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def inject_cookie_manually(li_at_value: str):
    """Write li_at cookie directly into the lijs Chrome profile via Playwright."""
    LIJS_PROFILE.mkdir(parents=True, exist_ok=True)

    print(f"\n📂 Writing session to: {LIJS_PROFILE}")

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(LIJS_PROFILE),
            executable_path=CHROME_PATH,
            headless=True,
        )
        page = browser.new_page()

        # Navigate to LinkedIn first so the cookie domain is set correctly
        page.goto("https://www.linkedin.com", wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(2000)

        # Inject li_at cookie
        browser.add_cookies([{
            "name":   "li_at",
            "value":  li_at_value,
            "domain": ".linkedin.com",
            "path":   "/",
            "secure": True,
            "httpOnly": True,
        }])

        # Reload to verify
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(3000)

        content = page.content()
        is_logged_in = "feed" in page.url or "mynetwork" in page.url or \
                       "Sign in" not in content[:2000]

        browser.close()

    if is_logged_in:
        print("✅ LinkedIn session saved successfully!")
        print("   You can now use LinkedIn search in the Job Agent UI.")
        return True
    else:
        print("❌ Cookie may be invalid or expired.")
        print("   Please get a fresh li_at cookie and try again.")
        return False


def get_instructions():
    print("""
How to get your li_at cookie (30 seconds):
──────────────────────────────────────────
1. Open Chrome and go to linkedin.com (you're already logged in)
2. Press F12  (or Cmd+Option+I on Mac) to open DevTools
3. Click the "Application" tab  (or "Storage" in Firefox)
4. In the left panel: Cookies → https://www.linkedin.com
5. Find the cookie named  li_at
6. Click on it and copy the full Value (it's a long string)
7. Paste it below when asked
""")


if __name__ == "__main__":
    print("🔗 LinkedIn Session Setup")
    print("=" * 40)

    # Check if already set up
    if LIJS_PROFILE.is_dir():
        # Quick check if already has a valid session
        from agent.linkedin_scraper import _get_chrome_profile
        if _get_chrome_profile():
            ans = input("\n⚠️  A LinkedIn profile already exists. Re-setup? (y/n): ").strip().lower()
            if ans != "y":
                print("Skipped. Existing session kept.")
                sys.exit(0)

    get_instructions()
    li_at = input("Paste your li_at cookie value here: ").strip()

    if not li_at:
        print("❌ No value entered. Exiting.")
        sys.exit(1)

    if len(li_at) < 20:
        print("❌ That looks too short to be a valid li_at cookie.")
        sys.exit(1)

    success = inject_cookie_manually(li_at)
    sys.exit(0 if success else 1)
