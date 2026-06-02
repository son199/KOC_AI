"""
auth_generator_grok.py

Manual session capture for Grok (X) — run once to save login state.

Usage:
    python scripts/auth_generator_grok.py

The browser will open headfully. Log in to X/Grok manually, then press Enter
in this terminal. The session is saved to scripts/storage_grok.json.
"""

import asyncio
import os
from pathlib import Path
from playwright.async_api import async_playwright

_SESSION_PATH = "scripts/storage_grok.json"
_GROK_URL = "https://grok.com"
_VERIFY_URL = "https://grok.com"


async def run() -> None:
    print("Initialising browser for Grok/X authentication...")
    os.makedirs("scripts", exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-extensions",
                "--disable-plugins",
            ],
            ignore_default_args=["--enable-automation"],
        )

        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768},
            ignore_https_errors=True,
        )

        # Erase automation fingerprint
        await context.add_init_script(
            """
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            window.chrome = { runtime: {} };
            """
        )

        page = await context.new_page()

        print(f"Navigating to {_GROK_URL} ...")
        await page.goto(_GROK_URL)

        print()
        print("=" * 60)
        print("ACTION REQUIRED")
        print("Complete the Grok / X sign-in in the opened browser window.")
        print("Once you are fully logged in and see the Grok interface,")
        print("press Enter here to save the session.")
        print("=" * 60)
        print()

        input("Press Enter when sign-in is complete...")

        # Verify
        print("Verifying session...")
        try:
            await page.goto(_VERIFY_URL, wait_until="networkidle", timeout=15_000)
            current_url = page.url
            if "x.com/login" in current_url or "x.com/i/flow" in current_url:
                print("Verification FAILED: still redirected to login. Please retry.")
            else:
                print("Verification SUCCESSFUL!")
                await context.storage_state(path=_SESSION_PATH)
                print(f"Session saved to: {_SESSION_PATH}")
        except Exception as exc:
            print(f"Verification error: {exc}")
            print("Saving state anyway...")
            await context.storage_state(path=_SESSION_PATH)
            print(f"Session saved to: {_SESSION_PATH}")

        await browser.close()
        print("Done.")


if __name__ == "__main__":
    asyncio.run(run())
