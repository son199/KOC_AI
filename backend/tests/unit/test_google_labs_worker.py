import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.koc_studio.workers.exceptions import SessionExpiredError
from app.koc_studio.workers.google_labs_worker import _async_generate_koc_visuals

@pytest.mark.asyncio
async def test_worker_raises_when_session_file_missing():
    # Set settings path to nonexistent path
    with patch("app.core.config.settings.GOOGLE_SESSION_FILE", "/nonexistent_session.json"):
        with pytest.raises(FileNotFoundError):
            await _async_generate_koc_visuals(None, "123", ["prompt1"], 1)

@patch("app.koc_studio.workers.google_labs_worker.async_playwright")
@pytest.mark.asyncio
async def test_session_expired_detection(mock_playwright):
    # Mock browser and session exist check
    mock_browser = AsyncMock()
    mock_context = AsyncMock()
    mock_page = AsyncMock()
    
    mock_context.new_page.return_value = mock_page
    mock_browser.new_context.return_value = mock_context
    
    # Mock playwright launch
    mock_p_instance = MagicMock()
    mock_p_instance.chromium.launch = AsyncMock(return_value=mock_browser)
    mock_playwright.return_value.__aenter__.return_value = mock_p_instance
    
    # Mock redirection to accounts URL
    mock_page.url = "https://accounts.google.com/signin/v2"

    with patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value='{"cookies": []}'):
        with pytest.raises(SessionExpiredError):
            await _async_generate_koc_visuals(None, "123", ["prompt1"], 1)
