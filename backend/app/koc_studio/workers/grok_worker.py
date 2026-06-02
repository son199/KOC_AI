"""
Grok Worker (Phase 9).

Celery task that generates video clips for each campaign scene using
Grok image-to-video (X / xAI). Requires a saved Playwright session
at settings.GROK_SESSION_FILE (scripts/storage_grok.json).
"""

import asyncio
import logging
from pathlib import Path

from app.celery_app import celery_app
from app.core.config import settings

logger = logging.getLogger("grok_worker")

_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"
_MIN_CLIP_BYTES = 100 * 1024   # 100 KB
_MAX_RETRIES_PER_SCENE = 2
_GROK_TOOL_URL = "https://grok.com"


def _clips_dir(campaign_id: str) -> Path:
    return _CAMPAIGN_BASE / campaign_id / "clips"


# ── Celery task ───────────────────────────────────────────────────────────────

@celery_app.task(
    name="workers.grok_worker.generate_scene_clips",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def generate_scene_clips_task(self, campaign_id: str) -> dict:
    try:
        return asyncio.run(_async_generate_scene_clips(campaign_id))
    except Exception as exc:
        logger.exception("Grok clip generation failed for campaign %s", campaign_id)
        raise self.retry(exc=exc)


# ── Async orchestrator ────────────────────────────────────────────────────────

async def _async_generate_scene_clips(campaign_id: str) -> dict:
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from sqlalchemy import select
    from sqlalchemy.orm.attributes import flag_modified
    from app.koc_studio.models.campaign import AffiliateCampaign

    engine = create_async_engine(settings.DATABASE_URL)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    async with async_session() as db:
        result = await db.execute(
            select(AffiliateCampaign).where(
                AffiliateCampaign.id == campaign_id  # type: ignore[arg-type]
            )
        )
        campaign = result.scalar_one_or_none()
        if campaign is None:
            raise ValueError(f"Campaign {campaign_id} not found")

        scenes = campaign.scene_plan.get("scenes", [])
        if not scenes:
            raise ValueError("No scenes found — run plan-scenes first")

        scene_images: dict = campaign.asset_paths.get("scene_images", {})

        clips_dir = _clips_dir(campaign_id)
        clips_dir.mkdir(parents=True, exist_ok=True)

        saved_clips: dict[int, str] = {}
        failed_scenes: list[int] = []

        async with _GrokSession() as page:
            for scene in scenes:
                index = scene["index"]
                image_path_str = scene_images.get(str(index)) or scene_images.get(index)
                video_prompt = scene.get("video_prompt", "")

                if not image_path_str:
                    logger.warning("Scene %d: no source image — skipping clip", index)
                    failed_scenes.append(index)
                    continue

                dest = clips_dir / f"scene_{index}.mp4"
                success = await _generate_clip_with_retry(
                    page,
                    image_path=Path(image_path_str),
                    video_prompt=video_prompt,
                    dest=dest,
                    scene_index=index,
                    duration_seconds=scene.get("duration_seconds", 5),
                )
                if success:
                    saved_clips[index] = str(dest)
                else:
                    failed_scenes.append(index)

        # Update campaign
        campaign.asset_paths["scene_clips"] = saved_clips
        if not failed_scenes:
            campaign.status = "clips_generated"
        else:
            campaign.status = "clips_partial"
            existing = campaign.render_report.get("failed_clip_scenes", [])
            campaign.render_report["failed_clip_scenes"] = existing + failed_scenes
        flag_modified(campaign, "asset_paths")
        flag_modified(campaign, "render_report")
        await db.commit()

    await engine.dispose()
    logger.info(
        "Campaign %s: %d clips saved, %d failed",
        campaign_id,
        len(saved_clips),
        len(failed_scenes),
    )
    return {
        "saved": saved_clips,
        "failed": failed_scenes,
        "status": campaign.status,
    }


# ── Playwright helpers ────────────────────────────────────────────────────────

class _GrokSession:
    """Async context manager for a Playwright browser with the Grok session."""

    def __init__(self) -> None:
        self._pw = None
        self._browser = None
        self._context = None

    async def __aenter__(self):
        from playwright.async_api import async_playwright

        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=True)
        self._context = await self._browser.new_context(
            storage_state=settings.GROK_SESSION_FILE,
            viewport={"width": 1280, "height": 900},
        )
        page = await self._context.new_page()
        return page

    async def __aexit__(self, *_):
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()


async def _generate_clip_with_retry(
    page,
    image_path: Path,
    video_prompt: str,
    dest: Path,
    scene_index: int,
    duration_seconds: float,
) -> bool:
    for attempt in range(1, _MAX_RETRIES_PER_SCENE + 1):
        try:
            await _generate_single_clip(page, image_path, video_prompt, dest, duration_seconds)
            if dest.exists() and dest.stat().st_size >= _MIN_CLIP_BYTES:
                logger.info("Scene %d clip saved (%d bytes)", scene_index, dest.stat().st_size)
                return True
            logger.warning(
                "Scene %d clip too small on attempt %d/%d",
                scene_index, attempt, _MAX_RETRIES_PER_SCENE,
            )
        except Exception:
            logger.exception(
                "Scene %d clip attempt %d/%d failed",
                scene_index, attempt, _MAX_RETRIES_PER_SCENE,
            )
    return False


async def _generate_single_clip(
    page, image_path: Path, video_prompt: str, dest: Path, duration_seconds: float
) -> None:
    """Navigate Grok, upload image, enter prompt, wait for video, download."""
    await page.goto(_GROK_TOOL_URL, timeout=30_000, wait_until="domcontentloaded")
    await page.wait_for_timeout(2000)

    # Upload image — try file input first, then drag-drop
    upload_input = page.locator("input[type='file']").first
    if await upload_input.count() > 0:
        await upload_input.set_input_files(str(image_path))
    else:
        logger.warning("No file input found — image upload skipped for scene at %s", image_path)

    await page.wait_for_timeout(1500)

    # Enter video prompt
    for selector in [
        "textarea[placeholder]",
        "[contenteditable='true']",
        "textarea",
    ]:
        el = page.locator(selector).first
        if await el.count() > 0:
            await el.fill(video_prompt)
            break

    # Click generate
    for selector in [
        "button[aria-label*='Generate']",
        "button:has-text('Generate')",
        "button[data-testid='generate']",
        "button[type='submit']",
    ]:
        btn = page.locator(selector).first
        if await btn.count() > 0:
            await btn.click()
            break

    # Wait for video generation (generous timeout)
    wait_ms = max(20_000, int(duration_seconds * 4_000))
    await page.wait_for_timeout(wait_ms)

    # Download video
    await _download_video(page, dest)


async def _download_video(page, dest: Path) -> None:
    """Try several strategies to obtain the generated video file."""
    # Strategy 1: href download link
    for selector in ["a[download][href$='.mp4']", "a[href*='video']"]:
        link = page.locator(selector).first
        if await link.count() > 0:
            href = await link.get_attribute("href") or ""
            if href:
                import httpx
                async with httpx.AsyncClient() as client:
                    resp = await client.get(href)
                    resp.raise_for_status()
                    dest.write_bytes(resp.content)
                return

    # Strategy 2: blob URL via JS fetch
    video_src = await page.evaluate(
        """() => {
            const v = document.querySelector('video');
            return v ? (v.src || v.currentSrc) : null;
        }"""
    )
    if video_src:
        if video_src.startswith("blob:"):
            data = await page.evaluate(
                """async (src) => {
                    const r = await fetch(src);
                    const buf = await r.arrayBuffer();
                    return Array.from(new Uint8Array(buf));
                }""",
                video_src,
            )
            dest.write_bytes(bytes(data))
            return
        if video_src.startswith("http"):
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(video_src)
                resp.raise_for_status()
                dest.write_bytes(resp.content)
            return

    raise RuntimeError("Could not locate generated video on Grok page")
