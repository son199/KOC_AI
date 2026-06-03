import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from pathlib import Path
import httpx

from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.services.voice_service import VoiceService
from app.koc_studio.workers.exceptions import VoiceSynthesisError, VoiceConfigError, VoiceAssetNotFoundError

@pytest.fixture
def mock_koc():
    return KOCProfile(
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

@pytest.mark.asyncio
@patch("google.generativeai.GenerativeModel")
async def test_generate_speaking_style_returns_all_required_keys(mock_model, mock_koc):
    mock_response = MagicMock()
    mock_response.text = (
        '{"tone": "friendly_expert", "pace": "medium", "sentence_style": "conversational", '
        '"use_slang": false, "cta_style": "friendly_invite", "trust_style": "honest_review", '
        '"do_say": ["a"], "do_not_say": ["b"], "sample_lines": ["c"], '
        '"filler_profile": {"filler_words": ["ừm"], "breath_pause_pattern": "medium", '
        '"sentence_ending_style": "neutral", "laugh_style": "subtle"}}'
    )
    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.return_value = mock_response
    mock_model.return_value = mock_model_instance

    service = VoiceService()
    # Mock jinja to avoid file reading issues
    with patch("jinja2.Template.render", return_value="some prompt"):
        res = await service.generate_speaking_style(mock_koc)

    assert res["tone"] == "friendly_expert"
    assert "filler_profile" in res
    assert res["do_say"] == ["a"]

@pytest.mark.asyncio
@patch("google.generativeai.GenerativeModel")
async def test_generate_speaking_style_retries_on_invalid_json(mock_model, mock_koc):
    mock_response_invalid = MagicMock()
    mock_response_invalid.text = "This is not json text!"
    mock_response_valid = MagicMock()
    mock_response_valid.text = (
        '{"tone": "friendly_expert", "pace": "medium", "sentence_style": "conversational", '
        '"use_slang": false, "cta_style": "friendly_invite", "trust_style": "honest_review", '
        '"do_say": ["a"], "do_not_say": ["b"], "sample_lines": ["c"], '
        '"filler_profile": {"filler_words": ["ừm"], "breath_pause_pattern": "medium", '
        '"sentence_ending_style": "neutral", "laugh_style": "subtle"}}'
    )

    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.side_effect = [mock_response_invalid, mock_response_valid]
    mock_model.return_value = mock_model_instance

    service = VoiceService()
    with patch("jinja2.Template.render", return_value="some prompt"):
        res = await service.generate_speaking_style(mock_koc)

    assert res["tone"] == "friendly_expert"
    assert mock_model_instance.generate_content.call_count == 2

@pytest.mark.asyncio
@patch("google.generativeai.GenerativeModel")
async def test_generate_speaking_style_raises_after_2_failures(mock_model, mock_koc):
    mock_response_invalid = MagicMock()
    mock_response_invalid.text = "This is not json text!"

    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.return_value = mock_response_invalid
    mock_model.return_value = mock_model_instance

    service = VoiceService()
    with patch("jinja2.Template.render", return_value="some prompt"):
        with pytest.raises(VoiceConfigError) as exc:
            await service.generate_speaking_style(mock_koc)
        assert "Gemini trả JSON không hợp lệ" in str(exc.value)

@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
async def test_synthesize_omnivoice_success(mock_post, tmp_path):
    mock_res = MagicMock()
    mock_res.status_code = 200
    mock_res.content = b"fake_audio" * 1000  # 10KB
    mock_post.return_value = mock_res

    service = VoiceService()
    output_path = tmp_path / "test.mp3"
    res = await service.synthesize_omnivoice("test text", {"voice_id": "test_voice"}, output_path)

    assert res.exists()
    assert res.stat().st_size > 5000

@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
async def test_synthesize_omnivoice_api_error_raises(mock_post, tmp_path):
    mock_res = MagicMock()
    mock_res.status_code = 500
    mock_res.text = "Internal Server Error"
    mock_post.return_value = mock_res

    service = VoiceService()
    output_path = tmp_path / "test.mp3"

    with pytest.raises(VoiceSynthesisError) as exc:
        await service.synthesize_omnivoice("test text", {"voice_id": "test_voice"}, output_path)
    assert "OmniVoice API lỗi 500" in str(exc.value)

@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
async def test_synthesize_omnivoice_too_small_raises(mock_post, tmp_path):
    mock_res = MagicMock()
    mock_res.status_code = 200
    mock_res.content = b"tiny"  # 4 bytes
    mock_post.return_value = mock_res

    service = VoiceService()
    output_path = tmp_path / "test.mp3"

    with pytest.raises(VoiceSynthesisError) as exc:
        await service.synthesize_omnivoice("test text", {"voice_id": "test_voice"}, output_path)
    assert "Audio quá nhỏ" in str(exc.value)

@pytest.mark.asyncio
@patch("google.generativeai.GenerativeModel")
async def test_build_voice_test_script_word_count(mock_model, mock_koc):
    mock_response = MagicMock()
    mock_response.text = "Chào các bạn! Hôm nay mình sẽ chia sẻ với các bạn một sản phẩm cực kì ưng ý mà mình vừa khám phá ra gần đây. Đây là [TÊN SẢN PHẨM] nha. Mọi người nhất định phải thử đó nha!"
    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.return_value = mock_response
    mock_model.return_value = mock_model_instance

    service = VoiceService()
    with patch("jinja2.Template.render", return_value="some prompt"):
        script = await service.build_voice_test_script(mock_koc, {"pace": "medium"})

    assert len(script.split()) >= 20
    assert "[TÊN SẢN PHẨM]" in script

@pytest.mark.asyncio
@patch("google.generativeai.GenerativeModel")
async def test_build_voice_test_script_too_short_raises(mock_model, mock_koc):
    mock_response = MagicMock()
    mock_response.text = "Chào các bạn nhé."
    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.return_value = mock_response
    mock_model.return_value = mock_model_instance

    service = VoiceService()
    with patch("jinja2.Template.render", return_value="some prompt"):
        with pytest.raises(VoiceConfigError) as exc:
            await service.build_voice_test_script(mock_koc, {"pace": "medium"})
        assert "Script quá ngắn" in str(exc.value)

def test_get_audio_duration_ffprobe_fallback(tmp_path):
    service = VoiceService()
    output_path = tmp_path / "fallback.mp3"
    # Create file of size 160000 bytes
    output_path.write_bytes(b"\x00" * 160000)

    # force fallback by mocking subprocess run error.
    # mutagen will naturally fail (or we mock it to fail by raising an error on any call)
    with patch("mutagen.mp3.MP3", side_effect=Exception("no mutagen"), create=True), \
         patch("subprocess.run", side_effect=Exception("no ffprobe")):
        duration = service.get_audio_duration(output_path)

    # 160000 / 16000 = 10.0 seconds
    assert duration == pytest.approx(10.0, abs=0.5)
