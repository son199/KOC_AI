import asyncio
import logging
from pathlib import Path
from playwright.async_api import async_playwright

from app.celery_app import celery_app
from app.core.config import settings

logger = logging.getLogger("session_monitor")

async def _async_check_session() -> dict:
    session_file = settings.GOOGLE_SESSION_FILE
    
    if not Path(session_file).exists():
        return {"valid": False, "reason": f"Session file {session_file} does not exist."}

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage"
            ]
        )

        context = await browser.new_context(
            storage_state=session_file,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )

        page = await context.new_page()
        
        try:
            await page.goto("https://labs.google/fx/vi/tools/flow", wait_until="networkidle", timeout=20000)
            
            # 1. Test redirect to login
            if "accounts.google.com" in page.url or "signin" in page.url:
                await browser.close()
                return {"valid": False, "reason": "Redirected to sign-in page."}

            # 2. Query selector check for prompt input presence
            input_element = await page.query_selector("textarea, [contenteditable='true']")
            if input_element is None:
                await browser.close()
                return {"valid": False, "reason": "Prompt input textarea element missing from viewport."}

            await browser.close()
            return {"valid": True, "reason": "Session is active and ready."}
            
        except Exception as e:
            await browser.close()
            return {"valid": False, "reason": f"Automation lookup failed: {str(e)}"}

@celery_app.task(name="workers.session_monitor.check_google_session")
def check_google_session() -> dict:
    """
    Celery Beat periodic task validating Google Session health parameters.
    """
    result = asyncio.run(_async_check_session())
    if not result["valid"]:
        logger.critical(
            f"CRITICAL ALARM: Google authentication session is INVALID! "
            f"Reason: {result['reason']}. "
            f"Please run: python scripts/auth_generator_google.py to restore access."
        )
        # Webhook / Email integrations can be dispatched here in production
    else:
        logger.info("Google Labs FX session check passed successfully.")
        
    return result

# Setup daily schedule configuration directly
from celery.schedules import crontab
celery_app.conf.beat_schedule = {
    "check-google-session-daily": {
        "task": "workers.session_monitor.check_google_session",
        "schedule": crontab(hour=8, minute=0), # Chạy lúc 8h sáng mỗi ngày
    },
}
