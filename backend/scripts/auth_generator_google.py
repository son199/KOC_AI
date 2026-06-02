import asyncio
import os
from pathlib import Path
from playwright.async_api import async_playwright

async def run():
    print("Initializing browser for Google authentication...")
    
    # Ensure scripts directory exists
    os.makedirs("scripts", exist_ok=True)
    session_path = "scripts/storage_google.json"

    async with async_playwright() as p:
        # 1. Launch headed browser
        browser = await p.chromium.launch(
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-extensions",
                "--disable-plugins",
            ],
            ignore_default_args=["--enable-automation"]
        )

        # 2. Create context with anti-fingerprint details
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            ignore_https_errors=True
        )

        # 3. Add script to erase automation trace
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            window.chrome = { runtime: {} };
        """)

        page = await context.new_page()

        # 4. Navigate to Google accounts
        print("Navigating to Google Sign In...")
        await page.goto("https://accounts.google.com")

        print("\n" + "="*60)
        print("IMPORTANT: Please complete the Google Sign-in within the opened browser window.")
        print("Once you are fully signed in and see your account dashboard, press Enter here to save...")
        print("="*60 + "\n")

        # 5. Wait for user command in shell
        input("Press Enter here when sign-in is complete...")

        # 6. Verify authentication
        print("Verifying session against Google Labs FX Flow...")
        try:
            await page.goto("https://labs.google/fx/vi/tools/flow", wait_until="networkidle", timeout=15000)
            current_url = page.url
            if "accounts.google.com" in current_url or "signin" in current_url:
                print("Verification FAILED: Still being redirected to Login page. Please try again.")
            else:
                print("Verification SUCCESSFUL! Signed in successfully.")
                # Save session state
                await context.storage_state(path=session_path)
                print(f"Session successfully saved to: {session_path}")
        except Exception as e:
            print(f"Verification error occurred: {e}")
            print("Will attempt to save state anyway...")
            await context.storage_state(path=session_path)
            print(f"Session saved to: {session_path}")

        await browser.close()
        print("Browser closed. Auth session generation complete.")

if __name__ == "__main__":
    asyncio.run(run())
