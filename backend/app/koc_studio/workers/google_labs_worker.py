import asyncio
import base64
import json
import logging
import time
import urllib.request
import shutil
from uuid import UUID
from urllib.parse import urlparse
from pathlib import Path
from playwright.async_api import async_playwright, Page

from app.celery_app import celery_app
from app.core.config import settings
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.workers.exceptions import (
    SessionExpiredError,
    ElementNotFoundError,
    ImageGenerationError
)

logger = logging.getLogger("google_labs_worker")


def _resolve_cdp_endpoint(cdp_url: str) -> str:
    with urllib.request.urlopen(f"{cdp_url.rstrip('/')}/json/version", timeout=10) as response:
        version_info = json.loads(response.read().decode("utf-8"))

    websocket_url = version_info.get("webSocketDebuggerUrl")
    if not websocket_url:
        raise RuntimeError(f"Chrome DevTools endpoint does not expose webSocketDebuggerUrl: {cdp_url}")

    parsed_http = urlparse(cdp_url)
    return websocket_url.replace("ws://127.0.0.1:9222", f"ws://{parsed_http.netloc}")

async def _update_koc_phase_status(koc_id: str, saved_files: list[str]):
    """
    Persist generated visual assets using the existing async database driver.
    """
    from sqlalchemy.orm.attributes import flag_modified
    from app.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        koc = await session.get(KOCProfile, UUID(koc_id))
        if koc:
            phase_status = dict(koc.phase_status or {})
            phase_status["phase_2"] = "started"

            asset_paths = dict(koc.asset_paths or {})
            # Store list of generated file paths in asset_paths
            asset_paths["generated_portraits"] = saved_files

            koc.phase_status = phase_status
            koc.asset_paths = asset_paths
            
            flag_modified(koc, "phase_status")
            flag_modified(koc, "asset_paths")
            await session.commit()
            logger.info(f"Database sync updated for KOC profile: {koc_id}")

async def _generate_single_image(
    page: Page,
    prompt_text: str,
    output_dir: Path,
    koc_id: str,
    index: int,
    expected_count: int = 1,
) -> list[Path]:
    """
    Executes defensive element interaction to send prompts and grab result images.
    Uses multi-tier download fallbacks.
    """
    # 1. Selector strategy for prompt textarea
    PROMPT_SELECTORS = [
        "textarea:not(.g-recaptcha-response)",
        "textarea[placeholder*='prompt']",
        "textarea[placeholder*='Describe']",
        "textarea[aria-label*='prompt']",
        "[data-testid='prompt-input']",
        "div[contenteditable='true']",
        "[contenteditable='true']"
    ]

    prompt_input = None
    for selector in PROMPT_SELECTORS:
        try:
            element = await page.wait_for_selector(selector, timeout=5000)
            if element:
                prompt_input = element
                logger.info(f"Prompt input resolved with selector: {selector}")
                break
        except Exception:
            continue

    if not prompt_input:
        composer_placeholder = page.locator("text=Bạn muốn tạo gì?").first
        try:
            if not await composer_placeholder.is_visible(timeout=5000):
                raise ElementNotFoundError("Flow composer placeholder is not visible")
            composer_box = await composer_placeholder.bounding_box()
            if not composer_box:
                raise ElementNotFoundError("Flow composer placeholder has no bounding box")
            await page.mouse.click(composer_box["x"] + 30, composer_box["y"] + 25)
            await asyncio.sleep(0.5)
            await page.keyboard.type(prompt_text, delay=30)
        except Exception as exc:
            debug_path = output_dir / f"error_no_input_{index}_{int(time.time())}.png"
            await page.screenshot(path=str(debug_path))
            raise ElementNotFoundError(f"Failed to locate prompt input on page. Snapshot: {debug_path}") from exc
    else:
        # Fill prompt
        await prompt_input.click()
        await prompt_input.fill("")
        await asyncio.sleep(0.5)
        await prompt_input.type(prompt_text, delay=30)
    await asyncio.sleep(1.0)

    # 2. Selector strategy for generate/submit button
    GENERATE_SELECTORS = [
        "button:has-text('arrow_forward')",
        "button[aria-label*='Submit']",
        "button[aria-label*='Send']",
        "button[aria-label*='Generate']",
        "button[aria-label*='Create']",
        "button:has-text('Generate')",
        "button:has-text('Tạo')",
        "button:has-text('Create')",
        "[data-testid='generate-button']",
        "button[type='submit']"
    ]

    generate_btn = None
    for selector in GENERATE_SELECTORS:
        try:
            btn = await page.wait_for_selector(selector, timeout=3000)
            if btn and await btn.is_enabled():
                generate_btn = btn
                break
        except Exception:
            continue

    if not generate_btn:
        logger.warning("Generate button not detected, pressing 'Enter' key as fallback")
        await page.keyboard.press("Enter")
    else:
        await generate_btn.click()

    # 3. Wait for image output selector (takes 20-60s)
    IMAGE_RESULT_SELECTORS = [
        "img[alt*='Hình ảnh được tạo']",
        "img[alt*='Hình ảnh']",
        "img[src*='media.getMediaUrlRedirect']",
        "img[alt*='generated']",
        "img[src*='blob:']",
        "[data-testid='generated-image'] img",
        ".generated-image img",
        "figure img",
        "img[width][height]"
    ]

    result_img = None
    for selector in IMAGE_RESULT_SELECTORS:
        try:
            element = await page.wait_for_selector(
                selector,
                timeout=90000,
                state="visible"
            )
            if element:
                src = await element.get_attribute("src")
                if src and len(src) > 50:
                    result_img = element
                    break
        except Exception:
            continue

    if not result_img:
        debug_path = output_dir / f"error_no_image_{index}_{int(time.time())}.png"
        await page.screenshot(path=str(debug_path))
        raise TimeoutError(f"Image generation timeout reached (90s). Screenshot: {debug_path}")

    # 4. Multi-tier Image Download Strategy
    expected_count = max(1, min(int(expected_count or 1), 4))
    candidates = await page.locator(", ".join(IMAGE_RESULT_SELECTORS)).element_handles()
    result_images = []
    seen_sources = set()

    for image in candidates:
        try:
            if not await image.is_visible():
                continue
            src = await image.get_attribute("src")
            box = await image.bounding_box()
            if not src:
                continue
            if not box or box["width"] < 120 or box["height"] < 120:
                continue
            if src and src in seen_sources:
                continue
            if src:
                seen_sources.add(src)
            result_images.append(image)
            if len(result_images) >= expected_count:
                break
        except Exception:
            continue

    if not result_images:
        result_images = [result_img]

    saved_paths = []
    for image_offset, image in enumerate(result_images[:expected_count]):
        output_filename = f"portrait_{index + image_offset + 1}_{int(time.time())}.png"
        output_path = output_dir / output_filename
        download_success = False

        try:
            img_src = await image.get_attribute("src")

            # Route A: Blob URL
            if img_src and img_src.startswith("blob:"):
                logger.info("Extracting blob URL via canvas conversion script")
                img_base64 = await page.evaluate("""
                    async (blobUrl) => {
                        const response = await fetch(blobUrl);
                        const blob = await response.blob();
                        return new Promise((resolve) => {
                            const reader = new FileReader();
                            reader.onloadend = () => resolve(reader.result);
                            reader.readAsDataURL(blob);
                        });
                    }
                """, img_src)
                img_data = img_base64.split(",")[1]
                with open(output_path, "wb") as f:
                    f.write(base64.b64decode(img_data))
                download_success = True

            # Route B: Direct HTTP URL
            elif img_src and img_src.startswith("http"):
                logger.info("Direct HTTP download path invoked")
                response = await page.request.get(img_src)
                with open(output_path, "wb") as f:
                    f.write(await response.body())
                download_success = True

        except Exception as e:
            logger.warning(f"URL extraction failed: {e}. Falling back to element screenshot.")

        # Route C: Element screenshot fallback
        if not download_success:
            try:
                logger.info("Capturing bounding-box element screenshot directly")
                await image.screenshot(path=str(output_path))
                download_success = True
            except Exception as screenshot_err:
                raise ImageGenerationError(f"All download avenues failed. Screenshot error: {screenshot_err}")

        # Verify PNG integrity
        if output_path.exists():
            file_size = output_path.stat().st_size
            if file_size < 50000:
                output_path.unlink()
                raise ValueError(f"Saved image is corrupted or too small ({file_size} bytes)")
            logger.info(f"Successfully saved image: {output_path} ({file_size/1024:.1f} KB)")
            saved_paths.append(output_path)

    if saved_paths:
        return saved_paths

    raise ImageGenerationError("File path validation failed post-generation.")


async def _enter_flow_workspace(page: Page) -> None:
    if "/project/" in page.url:
        return

    launch_selectors = [
        "button:has-text('Dự án mới')",
        "button:has-text('Get started')",
        "button:has-text('Try the Google Flow Agent')",
        "button:has-text('Create with Google Flow')",
        "text=Create with Google Flow",
        "button:has-text('Tạo bằng Google Flow')",
        "text=Tạo bằng Google Flow",
    ]

    for selector in launch_selectors:
        try:
            launch_button = page.locator(selector).first
            if await launch_button.is_visible(timeout=3000):
                logger.info("Opening Google Flow workspace with selector: %s", selector)
                await launch_button.click(force=True)
                await page.wait_for_timeout(7000)
                if "/project/" in page.url or await page.locator("text=Bạn muốn tạo gì?").first.is_visible(timeout=1000):
                    return
        except Exception:
            continue

    try:
        opened = await page.evaluate("""
            () => {
                const buttons = [...document.querySelectorAll("button")];
                const launchButton = buttons.find((button) => {
                    const text = button.innerText || "";
                    return text.includes("add_2") || text.includes("Dự án mới");
                });
                if (!launchButton) return false;

                const rect = launchButton.getBoundingClientRect();
                const x = rect.x + rect.width / 2;
                const y = rect.y + rect.height / 2;
                const target = document.elementFromPoint(x, y) || launchButton;
                ["pointerdown", "mousedown", "pointerup", "mouseup", "click"].forEach((type) => {
                    target.dispatchEvent(new MouseEvent(type, {
                        bubbles: true,
                        cancelable: true,
                        view: window,
                        clientX: x,
                        clientY: y,
                    }));
                });
                return true;
            }
        """)
        if opened:
            logger.info("Opening Google Flow workspace with DOM add_2 button")
            await page.wait_for_timeout(7000)
            if "/project/" in page.url or await page.locator("text=Bạn muốn tạo gì?").first.is_visible(timeout=1000):
                return
    except Exception:
        logger.exception("Failed to open Flow workspace via DOM add_2 button")


async def _open_latest_flow_project_if_needed(page: Page) -> None:
    if "/project/" in page.url:
        return

    await page.evaluate("window.scrollTo({ top: 620, behavior: 'instant' })")
    await page.wait_for_timeout(1000)

    project_url = await page.evaluate("""
        () => {
            const candidates = [...document.querySelectorAll("a[href*='/project/']")]
                .map((element) => {
                    const rect = element.getBoundingClientRect();
                    return { href: element.href, x: rect.x, y: rect.y, width: rect.width, height: rect.height };
                })
                .filter((item) =>
                    item.width > 120 &&
                    item.height > 80 &&
                    item.x >= 0 &&
                    item.y > 550 &&
                    item.y < window.innerHeight - 60
                )
                .sort((left, right) => left.y - right.y || left.x - right.x);

            const candidate = candidates[0];
            return candidate ? candidate.href : "";
        }
    """)

    if project_url:
        logger.info("Opening latest Google Flow project URL: %s", project_url)
        await page.goto(project_url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(5000)

    if "/project/" not in page.url:
        raise ElementNotFoundError("Failed to open a Google Flow project from the project grid")


async def _configure_flow_image_generation(page: Page, count: int) -> None:
    """
    Configure Flow composer for KOC portrait generation:
    image mode, 9:16 frame, and requested image count.
    """
    requested_count = max(1, min(int(count or 1), 4))
    count_label = "1x" if requested_count == 1 else f"x{requested_count}"

    try:
        mode_button = page.locator("button", has_text="Video ·").last
        if not await mode_button.is_visible(timeout=5000):
            mode_button = page.locator("button", has_text="Hình ảnh ·").last
        if not await mode_button.is_visible(timeout=5000):
            mode_button = page.locator("button", has_text="Nano Banana").last
        if not await mode_button.is_visible(timeout=5000):
            mode_button = page.locator("button", has_text="crop_").last

        mode_box = await mode_button.bounding_box(timeout=5000)
        if not mode_box:
            logger.warning("Flow generation settings button has no bounding box")
            return

        await page.mouse.click(
            mode_box["x"] + mode_box["width"] / 2,
            mode_box["y"] + mode_box["height"] / 2,
        )

        panel = page.locator("button:has-text('Hình ảnh')").first
        if not await panel.is_visible(timeout=5000):
            logger.warning("Flow generation settings panel did not open")
            return

        configured = {"imageSelected": False, "frameSelected": False, "countSelected": False}

        image_button = page.locator("button:has-text('Hình ảnh')").first
        image_box = await image_button.bounding_box(timeout=5000)
        if image_box:
            await page.mouse.click(image_box["x"] + image_box["width"] / 2, image_box["y"] + image_box["height"] / 2)
            configured["imageSelected"] = True
            await page.wait_for_timeout(300)

        frame_button = page.locator("button:has-text('9:16')").first
        frame_box = await frame_button.bounding_box(timeout=5000)
        if frame_box:
            await page.mouse.click(frame_box["x"] + frame_box["width"] / 2, frame_box["y"] + frame_box["height"] / 2)
            configured["frameSelected"] = True
            await page.wait_for_timeout(300)

        configured["countSelected"] = await page.evaluate(
            """
            ({ countLabel }) => {
                const candidates = [...document.querySelectorAll("button")]
                    .map((button) => {
                        const rect = button.getBoundingClientRect();
                        return { button, text: (button.innerText || "").trim(), rect };
                    })
                    .filter(({ text, rect }) =>
                        text === countLabel &&
                        rect.width > 20 &&
                        rect.height > 20 &&
                        rect.x >= 0 &&
                        rect.y >= 0 &&
                        rect.x < window.innerWidth &&
                        rect.y < window.innerHeight
                    );

                const candidate = candidates[candidates.length - 1];
                if (!candidate) return false;
                const x = candidate.rect.x + candidate.rect.width / 2;
                const y = candidate.rect.y + candidate.rect.height / 2;
                const target = document.elementFromPoint(x, y) || candidate.button;
                ["pointerdown", "mousedown", "pointerup", "mouseup", "click"].forEach((type) => {
                    target.dispatchEvent(new MouseEvent(type, {
                        bubbles: true,
                        cancelable: true,
                        view: window,
                        clientX: x,
                        clientY: y,
                    }));
                });
                return true;
            }
            """,
            {"countLabel": count_label},
        )
        await page.wait_for_timeout(300)

        current_mode = await page.evaluate("""
            () => {
                const buttons = [...document.querySelectorAll("button")];
                const selected = buttons.find((button) => {
                    const text = button.innerText || "";
                    return (
                        text.includes("Hình ảnh ·") ||
                        text.includes("Video ·") ||
                        text.includes("Nano Banana") ||
                        text.includes("crop_9_16") ||
                        text.includes("crop_16_9")
                    );
                });
                return selected ? selected.innerText : "";
            }
        """)
        logger.info("Flow image settings selected: %s; current mode: %s", configured, current_mode)

        await page.mouse.click(50, 500)
        await page.wait_for_timeout(500)
    except Exception:
        logger.exception("Failed to configure Google Flow image generation settings")

async def _async_generate_koc_visuals(task, koc_id: str, prompts: list[str], count: int) -> dict:
    session_file = settings.GOOGLE_SESSION_FILE
    output_dir = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets"
    output_dir.mkdir(parents=True, exist_ok=True)

    saved_files = []
    browser = None

    cdp_url = settings.GOOGLE_FLOW_CDP_URL
    if not cdp_url:
        if not Path(session_file).exists():
            raise FileNotFoundError(
                f"Google Labs session file not found at {session_file}. "
                "Run `cd backend && python scripts/auth_generator_google.py`, "
                "then restart backend/celery."
            )
        try:
            json.loads(Path(session_file).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise FileNotFoundError(
                f"Google Labs session file is invalid JSON at {session_file}. "
                "Delete it and re-run `cd backend && python scripts/auth_generator_google.py`."
            ) from exc

    async with async_playwright() as p:
        if cdp_url:
            logger.info("Connecting to real Chrome via CDP: %s", cdp_url)
            browser = await p.chromium.connect_over_cdp(_resolve_cdp_endpoint(cdp_url))
            context = browser.contexts[0] if browser.contexts else await browser.new_context()
            page = next(
                (existing_page for existing_page in context.pages if "labs.google/fx" in existing_page.url),
                None,
            )
            if not page:
                page = await context.new_page()
        else:
            browser = await p.chromium.launch(
                headless=settings.PLAYWRIGHT_HEADLESS,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-accelerated-2d-canvas",
                    "--no-first-run",
                    "--no-zygote",
                    "--disable-gpu",
                    "--window-size=1366,768",
                ]
            )

            context = await browser.new_context(
                storage_state=session_file,
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                viewport={"width": 1366, "height": 768},
                locale="vi-VN",
                timezone_id="Asia/Ho_Chi_Minh",
                ignore_https_errors=True
            )

            # Anti-detect script injection
            await context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
                Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
                Object.defineProperty(navigator, 'languages', { get: () => ['vi-VN', 'vi', 'en-US'] });
                window.chrome = { runtime: {}, loadTimes: function(){}, csi: function(){} };
                Object.defineProperty(navigator, 'permissions', {
                    query: (p) => Promise.resolve({ state: p.name === 'notifications' ? 'denied' : 'granted' })
                });
            """)

            page = await context.new_page()

        # Navigate to tools
        TARGET_URL = "https://labs.google/fx/vi/tools/flow"
        await page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=30000)

        # Redirection test (sign-in expired)
        if "accounts.google.com" in page.url or "signin" in page.url:
            if not cdp_url:
                await browser.close()
            raise SessionExpiredError("Google session expired. Re-authenticate via scripts/auth_generator_google.py")

        await _enter_flow_workspace(page)
        await _open_latest_flow_project_if_needed(page)
        await _configure_flow_image_generation(page, count)

        requested_count = max(1, min(int(count or 1), 4))
        prompt_text = prompts[0] if prompts else ""

        for i, prompt_text in enumerate([prompt_text]):
            logger.info(f"Processing image prompt variation {i+1}/1 for KOC {koc_id} with Flow count x{requested_count}")
            try:
                file_paths = await _generate_single_image(
                    page, prompt_text, output_dir, koc_id, i, requested_count
                )
                # Store the relative path or base path for simple url resolver integration
                saved_files.extend(file_path.name for file_path in file_paths)
                
                # Sleep briefly to avoid server rate spikes
                if i < 0:
                    await asyncio.sleep(3.0)
            except Exception as e:
                logger.exception("Failed to generate variation #%s", i + 1)
                saved_files.append(f"__error__:{e}")
                continue

        if cdp_url:
            pass
        else:
            await browser.close()

    errors = [entry.replace("__error__:", "", 1) for entry in saved_files if entry.startswith("__error__:")]
    saved_files = [entry for entry in saved_files if not entry.startswith("__error__:")]

    if not saved_files:
        details = "; ".join(errors) if errors else "no detailed variation error was captured"
        raise ImageGenerationError(f"Zero visuals successfully created. Details: {details}")

    if errors:
        logger.warning("Some visual variations failed for KOC %s: %s", koc_id, "; ".join(errors))

    if not saved_files:
        raise ImageGenerationError("Zero visuals successfully created.")

    # Synchronous DB update mapped back into Celery worker
    await _update_koc_phase_status(koc_id, saved_files)

    return {
        "koc_id": koc_id,
        "saved_files": saved_files,
        "count": len(saved_files),
        "status": "success"
    }

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(ImageGenerationError, TimeoutError),
    dont_autoretry_for=(SessionExpiredError, FileNotFoundError),
    rate_limit="2/m",
    name="workers.google_labs_worker.generate_koc_visuals"
)
def generate_koc_visuals(self, koc_id: str, prompts: list[str], count: int) -> dict:
    """Synchronous Celery task mapping back into async eventloop."""
    try:
        return asyncio.run(_async_generate_koc_visuals(self, koc_id, prompts, count))
    except (SessionExpiredError, FileNotFoundError):
        raise
    except Exception as exc:
        raise self.retry(exc=exc)

async def _async_setup_playwright_flow(p):
    cdp_url = settings.GOOGLE_FLOW_CDP_URL
    session_file = settings.GOOGLE_SESSION_FILE
    if cdp_url:
        logger.info("Connecting to real Chrome via CDP: %s", cdp_url)
        browser = await p.chromium.connect_over_cdp(_resolve_cdp_endpoint(cdp_url))
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = next(
            (existing_page for existing_page in context.pages if "labs.google/fx" in existing_page.url),
            None,
        )
        if not page:
            page = await context.new_page()
    else:
        browser = await p.chromium.launch(
            headless=settings.PLAYWRIGHT_HEADLESS,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-accelerated-2d-canvas",
                "--no-first-run",
                "--no-zygote",
                "--disable-gpu",
                "--window-size=1366,768",
            ]
        )

        context = await browser.new_context(
            storage_state=session_file,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            locale="vi-VN",
            timezone_id="Asia/Ho_Chi_Minh",
            ignore_https_errors=True
        )

        # Anti-detect script injection
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['vi-VN', 'vi', 'en-US'] });
            window.chrome = { runtime: {}, loadTimes: function(){}, csi: function(){} };
            Object.defineProperty(navigator, 'permissions', {
                query: (p) => Promise.resolve({ state: p.name === 'notifications' ? 'denied' : 'granted' })
            });
        """)

        page = await context.new_page()

    TARGET_URL = "https://labs.google/fx/vi/tools/flow"
    await page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=30000)

    if "accounts.google.com" in page.url or "signin" in page.url:
        if not cdp_url:
            await browser.close()
        raise SessionExpiredError("Google session expired. Re-authenticate via scripts/auth_generator_google.py")

    await _enter_flow_workspace(page)
    await _open_latest_flow_project_if_needed(page)
    return browser, context, page

async def _async_generate_face_candidates(task, koc_id: str, prompts: list[str]) -> dict:
    output_dir = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "faces"
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_files = []
    
    async with async_playwright() as p:
        browser, context, page = await _async_setup_playwright_flow(p)
        await _configure_flow_image_generation(page, count=1)

        for i, prompt in enumerate(prompts):
            logger.info(f"Generating face candidate {i+1}/{len(prompts)} for KOC {koc_id}")
            try:
                file_paths = await _generate_single_image(
                    page, prompt, output_dir, koc_id, i, expected_count=1
                )
                if file_paths:
                    raw_img = file_paths[0]
                    cropped_filename = f"face_candidate_{i+1}.png"
                    cropped_path = output_dir / cropped_filename
                    
                    from PIL import Image
                    img = Image.open(raw_img)
                    w, h = img.size
                    crop_size = min(w, int(h * 0.6))
                    left = (w - crop_size) // 2
                    top = int(h * 0.05)
                    right = left + crop_size
                    bottom = top + crop_size
                    cropped = img.crop((left, top, right, bottom)).resize((512, 512), Image.LANCZOS)
                    cropped.save(cropped_path, "PNG", quality=95)
                    
                    if raw_img.exists():
                        raw_img.unlink()
                        
                    saved_files.append(cropped_filename)
                
                await asyncio.sleep(2.0)
            except Exception as e:
                logger.exception(f"Failed to generate face candidate {i+1}")
                continue

        if not settings.GOOGLE_FLOW_CDP_URL:
            await browser.close()

    if not saved_files:
        raise ImageGenerationError("Zero face candidates successfully created.")

    from sqlalchemy.orm.attributes import flag_modified
    from app.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        koc = await session.get(KOCProfile, UUID(koc_id))
        if koc:
            asset_paths = dict(koc.asset_paths or {})
            asset_paths["face_candidates"] = saved_files
            koc.asset_paths = asset_paths
            flag_modified(koc, "asset_paths")
            await session.commit()

    return {"koc_id": koc_id, "saved_files": saved_files, "count": len(saved_files)}

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(ImageGenerationError, TimeoutError),
    dont_autoretry_for=(SessionExpiredError, FileNotFoundError),
    rate_limit="2/m",
    name="workers.google_labs_worker.generate_face_candidates"
)
def generate_face_candidates(self, koc_id: str, prompts: list[str]) -> dict:
    try:
        return asyncio.run(_async_generate_face_candidates(self, koc_id, prompts))
    except (SessionExpiredError, FileNotFoundError):
        raise
    except Exception as exc:
        raise self.retry(exc=exc)

async def _async_generate_body_references(task, koc_id: str, prompts: list[dict]) -> dict:
    output_dir = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "body"
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_files = {}

    # Chuẩn bị Face-Lock helpers
    from app.koc_studio.services.face_consistency_processor import get_face_lock_processor
    from app.koc_studio.services.character_dna_service import CharacterDNAService

    face_ref_path = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "faces" / "face_reference.png"
    hair_suffix = CharacterDNAService().build_hair_prompt_suffix(koc_id)
    face_lock = get_face_lock_processor()
    
    async with async_playwright() as p:
        browser, context, page = await _async_setup_playwright_flow(p)
        await _configure_flow_image_generation(page, count=1)

        for i, item in enumerate(prompts):
            shot_type = item["shot_type"]
            # Inject hair fingerprint vào prompt để lock tóc
            prompt = item["prompt"]
            if hair_suffix:
                prompt = f"{prompt}\n{hair_suffix}"
            filename = item["filename"]
            logger.info(f"Generating body reference {shot_type} for KOC {koc_id}")
            try:
                file_paths = await _generate_single_image(
                    page, prompt, output_dir, koc_id, i, expected_count=1
                )
                if file_paths:
                    target_path = output_dir / filename
                    if target_path.exists():
                        target_path.unlink()
                    shutil.move(str(file_paths[0]), str(target_path))
                    saved_files[shot_type] = filename

                    # ── Face-Lock Pipeline ─────────────────────────────────────
                    if face_ref_path.exists():
                        try:
                            lock_result = face_lock.process(target_path, koc_id, face_ref_path)
                            logger.info(
                                f"[FaceLock] body/{filename}: "
                                f"sim={lock_result['similarity_before']:.3f} → "
                                f"{lock_result['similarity_after']:.3f} [{lock_result['status']}]"
                            )
                        except Exception as lock_err:
                            logger.warning(f"[FaceLock] body/{filename} failed (non-blocking): {lock_err}")
                    # ──────────────────────────────────────────────────────────

                await asyncio.sleep(2.0)
            except Exception as e:
                logger.exception(f"Failed to generate body reference {shot_type}")
                continue

        if not settings.GOOGLE_FLOW_CDP_URL:
            await browser.close()

    if not saved_files:
        raise ImageGenerationError("Zero body references successfully created.")

    from sqlalchemy.orm.attributes import flag_modified
    from app.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        koc = await session.get(KOCProfile, UUID(koc_id))
        if koc:
            asset_paths = dict(koc.asset_paths or {})
            for st, fn in saved_files.items():
                db_key = f"body_{st}" if st in ["full_front", "waist_up", "close_up"] else f"body_{st}"
                if st == "full_body":
                    db_key = "body_full_front"
                elif st == "waist_up":
                    db_key = "body_waist_up"
                elif st == "close_up" or st == "close_up_review":
                    db_key = "body_close_up"
                asset_paths[db_key] = str(output_dir / fn)
            koc.asset_paths = asset_paths
            flag_modified(koc, "asset_paths")
            await session.commit()

    return {"koc_id": koc_id, "saved_files": saved_files}

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(ImageGenerationError, TimeoutError),
    dont_autoretry_for=(SessionExpiredError, FileNotFoundError),
    rate_limit="2/m",
    name="workers.google_labs_worker.generate_body_references"
)
def generate_body_references(self, koc_id: str, prompts: list[dict]) -> dict:
    try:
        return asyncio.run(_async_generate_body_references(self, koc_id, prompts))
    except (SessionExpiredError, FileNotFoundError):
        raise
    except Exception as exc:
        raise self.retry(exc=exc)

async def _async_generate_angle_pack(task, koc_id: str, prompts: list[dict]) -> dict:
    output_dir = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "angles"
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_files = {}

    # Chuẩn bị Face-Lock helpers
    from app.koc_studio.services.face_consistency_processor import get_face_lock_processor
    from app.koc_studio.services.character_dna_service import CharacterDNAService

    face_ref_path = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "faces" / "face_reference.png"
    hair_suffix = CharacterDNAService().build_hair_prompt_suffix(koc_id)
    face_lock = get_face_lock_processor()

    async with async_playwright() as p:
        browser, context, page = await _async_setup_playwright_flow(p)
        await _configure_flow_image_generation(page, count=1)

        for i, item in enumerate(prompts):
            angle_name = item["angle_name"]
            # Inject hair fingerprint vào prompt để lock tóc
            prompt = item["prompt"]
            if hair_suffix:
                prompt = f"{prompt}\n{hair_suffix}"
            filename = item["filename"]
            logger.info(f"Generating angle reference {angle_name} for KOC {koc_id}")
            try:
                file_paths = await _generate_single_image(
                    page, prompt, output_dir, koc_id, i, expected_count=1
                )
                if file_paths:
                    target_path = output_dir / filename
                    if target_path.exists():
                        target_path.unlink()
                    shutil.move(str(file_paths[0]), str(target_path))
                    saved_files[angle_name] = filename

                    # ── Face-Lock Pipeline ─────────────────────────────────────
                    if face_ref_path.exists():
                        try:
                            lock_result = face_lock.process(target_path, koc_id, face_ref_path)
                            logger.info(
                                f"[FaceLock] angles/{filename}: "
                                f"sim={lock_result['similarity_before']:.3f} → "
                                f"{lock_result['similarity_after']:.3f} [{lock_result['status']}]"
                            )
                        except Exception as lock_err:
                            logger.warning(f"[FaceLock] angles/{filename} failed (non-blocking): {lock_err}")
                    # ──────────────────────────────────────────────────────────

                await asyncio.sleep(2.0)
            except Exception as e:
                logger.exception(f"Failed to generate angle reference {angle_name}")
                continue

        if not settings.GOOGLE_FLOW_CDP_URL:
            await browser.close()

    if not saved_files:
        raise ImageGenerationError("Zero angle pack references successfully created.")

    from sqlalchemy.orm.attributes import flag_modified
    from app.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        koc = await session.get(KOCProfile, UUID(koc_id))
        if koc:
            asset_paths = dict(koc.asset_paths or {})
            for an, fn in saved_files.items():
                db_key = f"angle_{an}"
                if an == "front_direct":
                    db_key = "angle_front"
                elif an == "three_quarter_left":
                    db_key = "angle_3q_left"
                elif an == "three_quarter_right":
                    db_key = "angle_3q_right"
                elif an == "profile_left":
                    db_key = "angle_side_left"
                elif an == "holding_product":
                    db_key = "pose_holding_product"
                elif an == "presenting_explaining":
                    db_key = "pose_presenting"
                asset_paths[db_key] = str(output_dir / fn)
            koc.asset_paths = asset_paths
            flag_modified(koc, "asset_paths")
            await session.commit()

    return {"koc_id": koc_id, "saved_files": saved_files}

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(ImageGenerationError, TimeoutError),
    dont_autoretry_for=(SessionExpiredError, FileNotFoundError),
    rate_limit="2/m",
    name="workers.google_labs_worker.generate_angle_pack"
)
def generate_angle_pack(self, koc_id: str, prompts: list[dict]) -> dict:
    try:
        return asyncio.run(_async_generate_angle_pack(self, koc_id, prompts))
    except (SessionExpiredError, FileNotFoundError):
        raise
    except Exception as exc:
        raise self.retry(exc=exc)

async def _async_generate_expression_sheet(task, koc_id: str, prompts: list[dict]) -> dict:
    output_dir = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "expressions"
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_files = {}

    # Chuẩn bị Face-Lock helpers
    from app.koc_studio.services.face_consistency_processor import get_face_lock_processor

    face_ref_path = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "faces" / "face_reference.png"
    face_lock = get_face_lock_processor()

    async with async_playwright() as p:
        browser, context, page = await _async_setup_playwright_flow(p)
        await _configure_flow_image_generation(page, count=1)

        for i, item in enumerate(prompts):
            expression_name = item["expression_name"]
            prompt = item["prompt"]
            filename = item["filename"]
            logger.info(f"Generating expression reference {expression_name} for KOC {koc_id}")
            try:
                file_paths = await _generate_single_image(
                    page, prompt, output_dir, koc_id, i, expected_count=1
                )
                if file_paths:
                    target_path = output_dir / filename
                    if target_path.exists():
                        target_path.unlink()
                    shutil.move(str(file_paths[0]), str(target_path))
                    saved_files[expression_name] = filename

                    # ── Face-Lock Pipeline ─────────────────────────────────────
                    if face_ref_path.exists():
                        try:
                            lock_result = face_lock.process(target_path, koc_id, face_ref_path)
                            logger.info(
                                f"[FaceLock] expressions/{filename}: "
                                f"sim={lock_result['similarity_before']:.3f} → "
                                f"{lock_result['similarity_after']:.3f} [{lock_result['status']}]"
                            )
                        except Exception as lock_err:
                            logger.warning(f"[FaceLock] expressions/{filename} failed (non-blocking): {lock_err}")
                    # ──────────────────────────────────────────────────────────

                await asyncio.sleep(2.0)
            except Exception as e:
                logger.exception(f"Failed to generate expression reference {expression_name}")
                continue

        if not settings.GOOGLE_FLOW_CDP_URL:
            await browser.close()

    if not saved_files:
        raise ImageGenerationError("Zero expression sheet references successfully created.")

    from sqlalchemy.orm.attributes import flag_modified
    from app.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        koc = await session.get(KOCProfile, UUID(koc_id))
        if koc:
            asset_paths = dict(koc.asset_paths or {})
            for en, fn in saved_files.items():
                db_key = f"expr_{en}"
                if en == "smile_approachable":
                    db_key = "expr_smile"
                elif en == "speaking_engaging":
                    db_key = "expr_speaking"
                elif en == "sincere_honest":
                    db_key = "expr_sincere"
                asset_paths[db_key] = str(output_dir / fn)
            koc.asset_paths = asset_paths
            flag_modified(koc, "asset_paths")
            await session.commit()

    return {"koc_id": koc_id, "saved_files": saved_files}

@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(ImageGenerationError, TimeoutError),
    dont_autoretry_for=(SessionExpiredError, FileNotFoundError),
    rate_limit="2/m",
    name="workers.google_labs_worker.generate_expression_sheet"
)
def generate_expression_sheet(self, koc_id: str, prompts: list[dict]) -> dict:
    try:
        return asyncio.run(_async_generate_expression_sheet(self, koc_id, prompts))
    except (SessionExpiredError, FileNotFoundError):
        raise
    except Exception as exc:
        raise self.retry(exc=exc)
