import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from pathlib import Path
import httpx

from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.services.voice_service import (
    VoiceService,
    VoiceSynthesisError,
    VoiceConfigError,
    VoiceAssetNotFoundError
)

@pytest.fixture
def mock_koc():
    koc = KOCProfile(
        id="12345678-1234-5678-1234-567812345678",
        name="Chi Pu",
        market="VN",
        gender="female",
        age_range="25-34",
        main_niche="beauty",
        audience=["gen-z"],
        personality=["bubbly"],
        content_style="review",
        expertise_level="intermediate"
    )
    return koc

@pytest.mark.asyncio
@patch("google.generativeai.GenerativeModel")
async def test_generate_speaking_style_valid_json(mock_model, mock_koc):
    # Mock Gemini returning perfect JSON matching our required keys
    mock_response = MagicMock()
    mock_response.text = '{"tone": "friendly_expert", "pace": "medium", "sentence_style": "conversational", "use_slang": false, "cta_style": "friendly_invite", "trust_style": "honest_review"}'
    
    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.return_value = mock_response
    mock_model.return_value = mock_model_instance

    service = VoiceService()
    # Mock jinja template render to avoid file loading issues in test
    with patch("jinja2.Template.render", return_value="some template"):
        res = await service.generate_speaking_style(mock_koc)
        
    assert res["tone"] == "friendly_expert"
    assert res["pace"] == "medium"
    assert res["use_slang"] is False

@pytest.mark.asyncio
@patch("google.generativeai.GenerativeModel")
async def test_generate_speaking_style_invalid_json(mock_model, mock_koc):
    # Mock Gemini returning malformed text
    mock_response = MagicMock()
    mock_response.text = "This is not json text!"
    
    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.return_value = mock_response
    mock_model.return_value = mock_model_instance

    service = VoiceService()
    with patch("jinja2.Template.render", return_value="some template"):
        with pytest.raises(VoiceConfigError):
            await service.generate_speaking_style(mock_koc)

@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
async def test_synthesize_omnivoice_success(mock_post, tmp_path):
    # Mock httpx response with audio bytes > 5KB
    mock_res = MagicMock()
    mock_res.content = b"a" * 6000  # 6KB dummy audio file content
    mock_res.raise_for_status = MagicMock()
    mock_post.return_value = mock_res

    service = VoiceService()
    output_file = tmp_path / "voice_sample.mp3"
    
    res_path = await service.synthesize_omnivoice("hello world", {"voice_id": "test_voice"}, output_file)
    
    assert res_path.exists()
    assert res_path.stat().st_size == 6000

@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
async def test_synthesize_omnivoice_api_error(mock_post, tmp_path):
    # Mock httpx throwing HTTP status error (e.g. 500)
    mock_res = MagicMock()
    mock_res.status_code = 500
    mock_res.text = "Internal Server Error"
    
    mock_response_instance = MagicMock()
    mock_response_instance.status_code = 500
    mock_response_instance.text = "Internal Server Error"
    
    mock_post.side_effect = httpx.HTTPStatusError(
        message="500 Internal Server Error",
        request=MagicMock(),
        response=mock_response_instance
    )

    service = VoiceService()
    output_file = tmp_path / "voice_sample_err.mp3"
    
    with pytest.raises(VoiceSynthesisError):
        await service.synthesize_omnivoice("hello world", {"voice_id": "test_voice"}, output_file)
