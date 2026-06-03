import pytest
from unittest.mock import patch, MagicMock
from httpx import AsyncClient, ASGITransport
from pathlib import Path
import time

from app.main import app
from app.core.config import settings

@pytest.fixture
def voice_payload():
    return {
        "voice_config": {
            "voice_id": "vi_female_warm",
            "voice_name": "Linh — Warm Female",
            "gender": "female",
            "age_tone": "young_adult",
            "tone": "warm",
            "speed": 1.0,
            "pitch": 0,
            "emotion": "friendly",
            "stability": 0.75,
            "similarity_boost": 0.80,
            "style": 0.30,
            "use_speaker_boost": True
        },
        "speaking_style": {
            "tone": "friendly_expert",
            "pace": "medium",
            "sentence_style": "short_clear",
            "use_slang": False,
            "cta_style": "soft_direct",
            "trust_style": "honest_review",
            "do_say": ["a"],
            "do_not_say": ["b"],
            "sample_lines": ["c"],
            "filler_profile": {
                "filler_words": ["ừm"],
                "breath_pause_pattern": "medium",
                "sentence_ending_style": "neutral",
                "laugh_style": "subtle"
            }
        },
        "sample_script": "Xin chào, mình đang test giọng nói."
    }

@pytest.mark.asyncio
@patch("google.generativeai.GenerativeModel")
async def test_speaking_style_auto_generate_endpoint(mock_model):
    mock_response = MagicMock()
    mock_response.text = (
        '{"tone": "friendly_expert", "pace": "medium", "sentence_style": "short_clear", '
        '"use_slang": false, "cta_style": "soft_direct", "trust_style": "honest_review", '
        '"do_say": ["a"], "do_not_say": ["b"], "sample_lines": ["c"], '
        '"filler_profile": {"filler_words": ["ừm"], "breath_pause_pattern": "medium", '
        '"sentence_ending_style": "neutral", "laugh_style": "subtle"}}'
    )
    mock_model_instance = MagicMock()
    mock_model_instance.generate_content.return_value = mock_response
    mock_model.return_value = mock_model_instance

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Create a KOC profile with phase_1 status passed
        koc_res = await ac.post("/api/v1/kocs/", json={
            "name": "Chi Pu",
            "market": "VN",
            "gender": "female",
            "age_range": "25-34",
            "main_niche": "beauty",
            "audience": ["gen-z"],
            "personality": ["bubbly"],
            "expertise_level": "intermediate",
            "content_style": "review"
        })
        koc_id = koc_res.json()["id"]

        # update phase status first
        await ac.patch(f"/api/v1/kocs/{koc_id}", json={
            "phase_status": {"phase_1": "passed"}
        })

        response = await ac.post(f"/api/v1/voice/{koc_id}/speaking-style/auto-generate", json={
            "product_category_hint": "beauty products"
        })

        assert response.status_code == 200
        assert response.json()["tone"] == "friendly_expert"

        # clean up
        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
@patch("app.koc_studio.workers.voice_worker.generate_voice_sample_task.delay")
async def test_generate_sample_returns_task_id(mock_delay, voice_payload):
    mock_task = MagicMock()
    mock_task.id = "task-1234-5678"
    mock_delay.return_value = mock_task

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        koc_res = await ac.post("/api/v1/kocs/", json={
            "name": "Chi Pu",
            "market": "VN",
            "gender": "female",
            "age_range": "25-34",
            "main_niche": "beauty",
            "audience": ["gen-z"],
            "personality": ["bubbly"],
            "expertise_level": "intermediate",
            "content_style": "review"
        })
        koc_id = koc_res.json()["id"]

        start_time = time.time()
        response = await ac.post(f"/api/v1/voice/{koc_id}/samples/generate", json=voice_payload)
        end_time = time.time()

        assert response.status_code == 202
        assert response.json()["task_id"] == "task-1234-5678"
        assert (end_time - start_time) < 2.0

        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
@patch("app.koc_studio.services.voice_service.VoiceService.synthesize_omnivoice")
async def test_preview_endpoint_direct_audio(mock_synthesize):
    async def mock_write(text, voice_config, output_path):
        output_path.write_bytes(b"fake_audio" * 1000)
        return output_path
    mock_synthesize.side_effect = mock_write

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        koc_res = await ac.post("/api/v1/kocs/", json={
            "name": "Chi Pu",
            "market": "VN",
            "gender": "female",
            "age_range": "25-34",
            "main_niche": "beauty",
            "audience": ["gen-z"],
            "personality": ["bubbly"],
            "expertise_level": "intermediate",
            "content_style": "review"
        })
        koc_id = koc_res.json()["id"]

        response = await ac.post(f"/api/v1/voice/{koc_id}/preview", json={
            "text": "Chào các bạn nhé, đây là audio preview test.",
            "voice_config": {
                "voice_id": "vi_female_warm",
                "speed": 1.0
            }
        })

        assert response.status_code == 200
        assert response.headers["content-type"] == "audio/mpeg"

        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_preview_rejects_long_text():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post("/api/v1/voice/00000000-0000-0000-0000-000000000000/preview", json={
            "text": "C" * 101,  # 101 chars > 100 limit
            "voice_config": {
                "voice_id": "vi_female_warm",
                "speed": 1.0
            }
        })
        assert response.status_code == 422
        assert "must not exceed 100 characters" in response.json()["detail"]

@pytest.mark.asyncio
async def test_confirm_voice_updates_phase_3(voice_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        koc_res = await ac.post("/api/v1/kocs/", json={
            "name": "Chi Pu",
            "market": "VN",
            "gender": "female",
            "age_range": "25-34",
            "main_niche": "beauty",
            "audience": ["gen-z"],
            "personality": ["bubbly"],
            "expertise_level": "intermediate",
            "content_style": "review"
        })
        koc_id = koc_res.json()["id"]

        # Create dummy voice mp3 sample
        voice_dir = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "voice" / "samples"
        voice_dir.mkdir(parents=True, exist_ok=True)
        sample_file = voice_dir / "sample_candidate_1.mp3"
        sample_file.write_bytes(b"fake_audio" * 1000)

        confirm_payload = {
            "selected_sample_filename": "sample_candidate_1.mp3",
            "voice_config": voice_payload["voice_config"],
            "speaking_style": voice_payload["speaking_style"]
        }

        confirm_res = await ac.post(f"/api/v1/voice/{koc_id}/confirm", json=confirm_payload)
        assert confirm_res.status_code == 200

        # GET /kocs/{koc_id} to verify
        koc_get = await ac.get(f"/api/v1/kocs/{koc_id}")
        assert koc_get.status_code == 200
        koc_data = koc_get.json()
        assert koc_data["phase_status"]["phase_3"] == "passed"
        assert koc_data["voice_config"]["confirmed"] is True

        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_serve_sample_blocks_path_traversal():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/api/v1/voice/00000000-0000-0000-0000-000000000000/samples/../../.env")
        assert response.status_code in [400, 404]
        if response.status_code == 400:
            assert "path traversal" in response.json()["detail"]

@pytest.mark.asyncio
async def test_presets_endpoint_returns_list():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/api/v1/voice/presets")
        assert response.status_code == 200
        data = response.json()
        assert len(data) > 0
        for item in data:
            assert "id" in item
            assert "name" in item
            assert "gender" in item
            assert "suitable_niches" in item
