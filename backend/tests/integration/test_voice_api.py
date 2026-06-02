import pytest
from unittest.mock import patch, MagicMock
from httpx import AsyncClient, ASGITransport
from pathlib import Path

from app.main import app
from app.core.config import settings

@pytest.fixture
def voice_payload():
    return {
        "voice_config": {
            "voice_id": "female_young_warm",
            "voice_name": "Hoài Mỹ",
            "gender": "female",
            "tone": "warm",
            "speed": 1.0,
            "pitch": 0,
            "emotion": "friendly",
            "stability": 0.75
        },
        "speaking_style": {
            "tone": "friendly_expert",
            "pace": "medium",
            "sentence_style": "conversational",
            "use_slang": False,
            "cta_style": "friendly_invite",
            "trust_style": "honest_review"
        },
        "sample_script": "Xin chào, mình đang test giọng nói."
    }

@patch("app.koc_studio.workers.voice_worker.generate_voice_sample_task.delay")
@pytest.mark.asyncio
async def test_generate_voice_sample_returns_task_id(mock_delay, voice_payload):
    # Mock celery task dispatch
    mock_task = MagicMock()
    mock_task.id = "test-voice-task-id-5678"
    mock_delay.return_value = mock_task

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Create a new profile
        create_res = await ac.post("/api/v1/kocs/", json={
            "name": "Hoài Lâm",
            "market": "VN",
            "gender": "male",
            "age_range": "25-34",
            "main_niche": "tech",
            "audience": ["millennial"],
            "personality": ["calm"],
            "expertise_level": "expert",
            "content_style": "tutorial"
        })
        koc_id = create_res.json()["id"]

        response = await ac.post(f"/api/v1/voice/{koc_id}/generate-sample", json=voice_payload)
        
        assert response.status_code == 202
        res_data = response.json()
        assert res_data["task_id"] == "test-voice-task-id-5678"
        assert res_data["koc_id"] == koc_id

        # Clean up
        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_confirm_voice_updates_phase_3(voice_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Create a profile
        create_res = await ac.post("/api/v1/kocs/", json={
            "name": "Thảo Vân",
            "market": "VN",
            "gender": "female",
            "age_range": "18-24",
            "main_niche": "beauty",
            "audience": ["gen-z"],
            "personality": ["bubbly"],
            "expertise_level": "beginner",
            "content_style": "review"
        })
        koc_id = create_res.json()["id"]

        # Create dummy voice mp3 sample on local storage to satisfy validation
        voice_dir = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets" / "voice"
        voice_dir.mkdir(parents=True, exist_ok=True)
        dummy_file = voice_dir / "sample_voice_locked.mp3"
        with open(dummy_file, "wb") as f:
            f.write(b"dummy data" * 100)

        confirm_payload = {
            "selected_sample_filename": "sample_voice_locked.mp3",
            "voice_config": voice_payload["voice_config"],
            "speaking_style": voice_payload["speaking_style"]
        }

        response = await ac.post(f"/api/v1/voice/{koc_id}/confirm", json=confirm_payload)
        
        assert response.status_code == 200
        res_data = response.json()
        assert res_data["phase_status"]["phase_3"] == "passed"
        assert res_data["asset_paths"]["sample_voice"] == "sample_voice_locked.mp3"

        # Clean up
        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_serve_voice_asset_path_traversal_blocked():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/api/v1/voice/00000000-0000-0000-0000-000000000000/assets/../../.env")
        assert response.status_code in (400, 404)
