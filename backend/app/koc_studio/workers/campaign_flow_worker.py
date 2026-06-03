"""
Campaign Flow Worker (Phase 9).

Celery task that generates scene images for a campaign using Google Flow (Imagen).
Reuses the Google Labs Playwright session from Phase 2.
"""

import asyncio
import logging
from pathlib import Path

from app.celery_app import celery_app
from app.core.config import settings

logger = logging.getLogger("campaign_flow_worker")

_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"
_MIN_IMAGE_BYTES = 10 * 1024  # 10 KB
_MAX_RETRIES_PER_SCENE = 2


def _campaign_images_dir(campaign_id: str) -> Path:
    return _CAMPAIGN_BASE / campaign_id / "images"


# ── Celery task ───────────────────────────────────────────────────────────────

@celery_app.task(
    name="workers.campaign_flow_worker.generate_scene_images",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def generate_scene_images_task(self, campaign_id: str) -> dict:
    try:
        return asyncio.run(_async_generate_scene_images(campaign_id))
    except Exception as exc:
        logger.exception("Scene image generation failed for campaign %s", campaign_id)
        raise self.retry(exc=exc)


# ── Async orchestrator ────────────────────────────────────────────────────────

async def _async_generate_scene_images(campaign_id: str) -> dict:
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from sqlalchemy import select
    from sqlalchemy.orm.attributes import flag_modified
    from app.koc_studio.models.campaign import AffiliateCampaign
    from app.koc_studio.services.face_consistency_processor import get_face_lock_processor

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

        images_dir = _campaign_images_dir(campaign_id)
        images_dir.mkdir(parents=True, exist_ok=True)

        # Face-lock setup: lấy koc_id và face_reference_path
        koc_id = str(campaign.koc_id) if hasattr(campaign, "koc_id") else None
        face_ref_path = None
        if koc_id:
            face_ref_path = (
                Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "faces" / "face_reference.png"
            )
            if not face_ref_path.exists():
                face_ref_path = None
        face_lock = get_face_lock_processor() if face_ref_path else None

        saved_paths: dict[int, str] = {}
        failed_scenes: list[int] = []

        async with _open_google_session() as page:
            for scene in scenes:
                index = scene["index"]
                image_prompt = scene.get("image_prompt", "")
                if not image_prompt:
                    logger.warning("Scene %d has no image_prompt — skipping", index)
                    failed_scenes.append(index)
                    continue

                dest = images_dir / f"scene_{index}.png"
                success = await _generate_scene_image_with_retry(
                    page, image_prompt, dest, index
                )
                if success:
                    saved_paths[index] = str(dest)

                    # ── Face-Lock Pipeline ───────────────────────────────────
                    if face_lock and koc_id and face_ref_path:
                        try:
                            lock_result = face_lock.process(dest, koc_id, face_ref_path)
                            logger.info(
                                "Scene %d face-lock: sim=%.3f→%.3f [%s]",
                                index,
                                lock_result["similarity_before"],
                                lock_result["similarity_after"],
                                lock_result["status"],
                            )
                        except Exception as lock_err:
                            logger.warning("Scene %d face-lock failed (non-blocking): %s", index, lock_err)
                    # ────────────────────────────────────────────────────────
                    failed_scenes.append(index)

        # Update campaign
        campaign.asset_paths["scene_images"] = saved_paths
        if not failed_scenes:
            campaign.status = "images_generated"
        else:
            campaign.status = "images_partial"
            campaign.render_report["failed_image_scenes"] = failed_scenes
        flag_modified(campaign, "asset_paths")
        flag_modified(campaign, "render_report")
        await db.commit()

    await engine.dispose()
    logger.info(
        "Campaign %s: %d images saved, %d failed",
        campaign_id,
        len(saved_paths),
        len(failed_scenes),
    )
    return {
        "saved": saved_paths,
        "failed": failed_scenes,
        "status": campaign.status,
    }


# ── Playwright helpers ────────────────────────────────────────────────────────

class _open_google_session:
    """Async context manager that opens a Playwright browser with the Google session."""

    def __init__(self) -> None:
        self._pw = None
        self._browser = None
        self._context = None
        self.page = None

    async def __aenter__(self):
        from playwright.async_api import async_playwright

        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=True)
        self._context = await self._browser.new_context(
            storage_state=settings.GOOGLE_SESSION_FILE,
            viewport={"width": 1280, "height": 900},
        )
        self.page = await self._context.new_page()
        return self.page

    async def __aexit__(self, *_):
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()


async def _generate_scene_image_with_retry(
    page, image_prompt: str, dest: Path, scene_index: int
) -> bool:
    """Try to generate image for one scene, retrying up to _MAX_RETRIES_PER_SCENE times."""
    for attempt in range(1, _MAX_RETRIES_PER_SCENE + 1):
        try:
            await _generate_single_image(page, image_prompt, dest)
            if dest.exists() and dest.stat().st_size >= _MIN_IMAGE_BYTES:
                logger.info("Scene %d image saved (%d bytes)", scene_index, dest.stat().st_size)
                return True
            logger.warning(
                "Scene %d image too small on attempt %d/%d",
                scene_index, attempt, _MAX_RETRIES_PER_SCENE,
            )
        except Exception:
            logger.exception(
                "Scene %d image attempt %d/%d failed",
                scene_index, attempt, _MAX_RETRIES_PER_SCENE,
            )
    return False


async def _generate_single_image(page, prompt: str, dest: Path) -> None:
    """
    Navigate to Google Labs ImageFX, enter prompt, download result.
    Defensive selectors — falls back to alternatives on each step.
    """
    await page.goto(
        "https://labs.google/fx/tools/image-fx",
        timeout=30_000,
        wait_until="domcontentloaded",
    )
    await page.wait_for_timeout(2000)

    # Enter prompt
    for selector in [
        "textarea[placeholder]",
        "[contenteditable='true']",
        "textarea",
    ]:
        el = page.locator(selector).first
        if await el.count() > 0:
            await el.fill(prompt)
            break

    # Click generate
    for selector in [
        "button[aria-label*='Generate']",
        "button[aria-label*='generate']",
        "button:has-text('Generate')",
        "[data-testid='generate-button']",
    ]:
        btn = page.locator(selector).first
        if await btn.count() > 0:
            await btn.click()
            break

    # Wait for result
    await page.wait_for_timeout(15_000)

    # Download — prefer direct href download then blob fetch
    for img_selector in [
        "img[data-testid='generated-image']",
        ".generated-image img",
        "img[alt*='generated']",
        "img[src^='blob']",
        "img[src^='data']",
    ]:
        imgs = page.locator(img_selector)
        if await imgs.count() > 0:
            src = await imgs.first.get_attribute("src") or ""
            if src.startswith("blob:"):
                image_data = await page.evaluate(
                    """async (src) => {
                        const r = await fetch(src);
                        const buf = await r.arrayBuffer();
                        return Array.from(new Uint8Array(buf));
                    }""",
                    src,
                )
                dest.write_bytes(bytes(image_data))
            elif src.startswith("data:image"):
                import base64
                header, encoded = src.split(",", 1)
                del header  # suppress unused variable
                dest.write_bytes(base64.b64decode(encoded))
            else:
                import httpx
                async with httpx.AsyncClient() as client:
                    resp = await client.get(src)
                    resp.raise_for_status()
                    dest.write_bytes(resp.content)
            return

    raise RuntimeError("Could not locate generated image on page")
