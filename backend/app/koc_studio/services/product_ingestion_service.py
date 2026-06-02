"""
Product Ingestion Service (Phase 9).

Extracts product info from a URL (Playwright) or an uploaded image,
then creates a product_master.png for use across the campaign.
"""

import logging
import shutil
from pathlib import Path
from uuid import UUID

from fastapi import UploadFile

from app.core.config import settings

logger = logging.getLogger("product_ingestion_service")

_ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_CAMPAIGN_BASE = Path(settings.STORAGE_BASE_PATH).parent / "campaigns"


def _campaign_dir(campaign_id: UUID) -> Path:
    return _CAMPAIGN_BASE / str(campaign_id)


# ── Product info dataclass ────────────────────────────────────────────────────

class ProductInfo:
    """Extracted metadata about a product."""

    def __init__(
        self,
        title: str = "",
        price: str = "",
        description: str = "",
        image_urls: list[str] | None = None,
        bullets: list[str] | None = None,
        source_type: str = "unknown",
        source_url: str = "",
        screenshot_path: str = "",
    ) -> None:
        self.title = title
        self.price = price
        self.description = description
        self.image_urls: list[str] = image_urls or []
        self.bullets: list[str] = bullets or []
        self.source_type = source_type
        self.source_url = source_url
        self.screenshot_path = screenshot_path

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "price": self.price,
            "description": self.description,
            "image_urls": self.image_urls,
            "bullets": self.bullets,
            "source_type": self.source_type,
            "source_url": self.source_url,
            "screenshot_path": self.screenshot_path,
        }


# ── Playwright product URL ingestion ─────────────────────────────────────────

async def _extract_first_text(page, selectors: list[str], max_len: int) -> str:
    """Return the stripped text of the first matching selector, or empty string."""
    for selector in selectors:
        el = page.locator(selector).first
        if await el.count() > 0:
            return (await el.inner_text()).strip()[:max_len]
    return ""


async def _extract_bullets(page) -> list[str]:
    bullets: list[str] = []
    for selector in ["ul.product-features li", ".product-bullets li"]:
        items = page.locator(selector)
        count = await items.count()
        if count > 0:
            for i in range(min(count, 8)):
                text = (await items.nth(i).inner_text()).strip()
                if text:
                    bullets.append(text[:200])
            break
    return bullets


async def _extract_image_urls(page) -> list[str]:
    images: list[str] = []
    for selector in [
        "img[data-testid='product-image']",
        ".product-image img",
        ".pdp-image img",
    ]:
        imgs = page.locator(selector)
        count = await imgs.count()
        if count > 0:
            for i in range(min(count, 5)):
                src = await imgs.nth(i).get_attribute("src") or ""
                if src and src.startswith("http"):
                    images.append(src)
            break
    return images


async def _scrape_page(page, info: "ProductInfo", screenshot_path: "Path") -> None:
    """Populate a ProductInfo object from an already-loaded Playwright page."""
    info.title = await _extract_first_text(
        page,
        ["h1", "[data-testid='product-title']", ".product-title"],
        200,
    )
    info.price = await _extract_first_text(
        page,
        ["[data-testid='price']", ".product-price", ".price", "[itemprop='price']"],
        50,
    )
    info.description = await _extract_first_text(
        page,
        [
            "[data-testid='product-description']",
            ".product-description",
            "#product-description",
            "[itemprop='description']",
        ],
        1000,
    )
    info.bullets = await _extract_bullets(page)
    info.image_urls = await _extract_image_urls(page)
    await page.screenshot(path=str(screenshot_path), full_page=False)
    info.screenshot_path = str(screenshot_path)


async def ingest_product_url(url: str, campaign_id: UUID) -> ProductInfo:
    """
    Open a product URL with Playwright, extract basic info, take a screenshot.
    Falls back gracefully if selectors don't match.
    """
    from playwright.async_api import async_playwright

    product_dir = _campaign_dir(campaign_id) / "product"
    product_dir.mkdir(parents=True, exist_ok=True)
    screenshot_path = product_dir / "product_screenshot.png"

    info = ProductInfo(source_type="product_page", source_url=url)

    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/125.0.0.0 Safari/537.36"
                ),
            )
            page = await context.new_page()
            await page.goto(url, timeout=30_000, wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)
            await _scrape_page(page, info, screenshot_path)
            await browser.close()

    except Exception:
        logger.exception("Playwright product ingestion failed for URL %s", url)
        info.source_type = "product_page_partial"

    return info


# ── Uploaded image handling ───────────────────────────────────────────────────

async def save_uploaded_product_image(file: UploadFile, campaign_id: UUID) -> Path:
    """Validate and save an uploaded product image."""
    if file.content_type not in _ALLOWED_IMAGE_TYPES:
        raise ValueError(
            f"Unsupported image type: {file.content_type}. "
            f"Allowed: {_ALLOWED_IMAGE_TYPES}"
        )
    product_dir = _campaign_dir(campaign_id) / "product"
    product_dir.mkdir(parents=True, exist_ok=True)
    ext = "png" if file.content_type == "image/png" else "jpg"
    dest = product_dir / f"original.{ext}"
    content = await file.read()
    dest.write_bytes(content)
    logger.info("Saved uploaded product image to %s (%d bytes)", dest, len(content))
    return dest


# ── Product master image ──────────────────────────────────────────────────────

def create_product_master(image_path: Path, campaign_id: UUID) -> Path:
    """
    Create product_master.png.

    Attempt background removal if `rembg` is installed.
    If not available, copies the original and records a warning.
    Always outputs a PNG.
    """
    product_dir = _campaign_dir(campaign_id) / "product"
    product_dir.mkdir(parents=True, exist_ok=True)
    output_path = product_dir / "product_master.png"

    try:
        from rembg import remove as rembg_remove  # optional dependency
        from PIL import Image
        import io

        with Image.open(image_path) as img:
            img_bytes = io.BytesIO()
            img.save(img_bytes, format="PNG")
            result_bytes = rembg_remove(img_bytes.getvalue())
        output_path.write_bytes(result_bytes)
        logger.info("Background removed; product_master saved to %s", output_path)

    except ImportError:
        shutil.copy2(image_path, output_path)
        logger.warning(
            "rembg not installed — product_master copied without background removal: %s",
            output_path,
        )
    except Exception:
        logger.exception("Background removal failed; using original for product_master")
        shutil.copy2(image_path, output_path)

    return output_path
