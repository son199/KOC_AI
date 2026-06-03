import asyncio
import os
import json
import subprocess
import urllib.request
from pathlib import Path
from playwright.async_api import async_playwright

FLOW_URL = "https://labs.google/fx/vi/tools/flow"
SESSION_PATH = Path("scripts/storage_google.json")
CDP_URL = "http://127.0.0.1:9222"


def _chrome_executable() -> str:
    candidates = [
        os.environ.get("CHROME_PATH"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Chrome executable not found. Set CHROME_PATH to chrome.exe.")


def _user_data_dir() -> Path:
    return Path(os.environ.get(
        "CHROME_USER_DATA_DIR",
        str(Path(os.environ["LOCALAPPDATA"]) / "Google" / "Chrome" / "User Data")
    ))


def _resolve_profile_directory(user_data_dir: Path) -> str:
    requested = os.environ.get("CHROME_PROFILE_DIRECTORY")
    if requested:
        return requested

    requested_name = os.environ.get("CHROME_PROFILE_NAME", "ST")
    local_state = user_data_dir / "Local State"
    if local_state.exists():
        data = json.loads(local_state.read_text(encoding="utf-8"))
        info_cache = data.get("profile", {}).get("info_cache", {})
        for directory, info in info_cache.items():
            if info.get("name", "").casefold() == requested_name.casefold():
                return directory

        print("Chrome profile name was not found. Available profiles:")
        for directory, info in info_cache.items():
            print(f"  {directory}: {info.get('name', '')} ({info.get('user_name', '')})")

    return "Default"


def _cdp_is_ready() -> bool:
    try:
        with urllib.request.urlopen(f"{CDP_URL}/json/version", timeout=1) as response:
            return response.status == 200
    except Exception:
        return False


def _launch_real_chrome() -> subprocess.Popen:
    chrome_path = _chrome_executable()
    user_data_dir = _user_data_dir()
    profile_directory = _resolve_profile_directory(user_data_dir)

    print(f"Launching real Chrome: {chrome_path}")
    print(f"Using user data dir: {user_data_dir}")
    print(f"Using profile directory: {profile_directory}")
    print("If Chrome refuses to start, close all Chrome windows and run this script again.")

    return subprocess.Popen([
        chrome_path,
        "--remote-debugging-port=9222",
        "--remote-debugging-address=0.0.0.0",
        f"--user-data-dir={user_data_dir}",
        f"--profile-directory={profile_directory}",
        FLOW_URL,
    ])


async def run():
    print("Initializing real Chrome session export for Google Labs FX...")
    
    # Ensure scripts directory exists
    os.makedirs("scripts", exist_ok=True)

    async with async_playwright() as p:
        if not _cdp_is_ready():
            _launch_real_chrome()
            for _ in range(30):
                if _cdp_is_ready():
                    break
                await asyncio.sleep(1)

        if not _cdp_is_ready():
            raise RuntimeError("Chrome DevTools port 9222 is not available.")

        browser = await p.chromium.connect_over_cdp(CDP_URL)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(FLOW_URL, wait_until="domcontentloaded", timeout=30000)

        print("\n" + "="*60)
        print("Use the opened REAL Chrome window to access Google Labs FX Flow.")
        print("If Flow is already open and signed in, press Enter here to save.")
        print("If not signed in, sign in manually in your normal Chrome profile first.")
        print("="*60 + "\n")

        input("Press Enter here when Google Flow is open and authenticated...")

        print("Verifying session against Google Labs FX Flow...")
        try:
            await page.goto(FLOW_URL, wait_until="domcontentloaded", timeout=30000)
            current_url = page.url
            if "accounts.google.com" in current_url or "signin" in current_url:
                print("Verification FAILED: Still being redirected to Login page.")
            else:
                print("Verification SUCCESSFUL! Signed in successfully.")
                await context.storage_state(path=str(SESSION_PATH))
                print(f"Session successfully saved to: {SESSION_PATH}")
        except Exception as e:
            print(f"Verification error occurred: {e}")
            print("Will attempt to save state anyway...")
            await context.storage_state(path=str(SESSION_PATH))
            print(f"Session saved to: {SESSION_PATH}")

        await browser.close()
        print("Auth session export complete.")

if __name__ == "__main__":
    asyncio.run(run())
