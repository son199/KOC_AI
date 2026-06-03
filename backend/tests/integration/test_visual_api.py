import pytest
from unittest.mock import patch, MagicMock
from httpx import AsyncClient, ASGITransport
from app.main import app
from uuid import uuid4
from datetime import datetime
from app.koc_studio.models.schemas import VisualIdentityPack

@pytest.fixture
def valid_payload():
    return {
        "name": "Chi Pu Official",
        "market": "VN",
        "gender": "female",
        "age_range": "25-34",
        "main_niche": "beauty",
        "audience": ["gen-z", "millennial"],
        "personality": ["bubbly", "relatable"],
        "expertise_level": "intermediate",
        "content_style": "review"
    }

@patch("app.koc_studio.api.v1.visual_router.generate_face_candidates.delay")
@pytest.mark.asyncio
async def test_face_generate_returns_task_id(mock_delay, valid_payload):
    mock_task = MagicMock()
    mock_task.id = "test-face-task-id"
    mock_delay.return_value = mock_task

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Create a new profile
        create_res = await ac.post("/api/v1/kocs/", json=valid_payload)
        koc_data = create_res.json()
        koc_id = koc_data["id"]

        # Mock phase_1 passed, settings checks, and Gemini prompt generation
        with patch("app.koc_studio.services.koc_service.KOCService.get_koc_or_404") as mock_get, \
             patch("app.koc_studio.api.v1.visual_router.face_anchor_service.generate_face_prompts", return_value=["Mocked prompt"]) as mock_prompt_gen, \
             patch("app.koc_studio.api.v1.visual_router.settings") as mock_settings:
            
            koc_mock = MagicMock()
            koc_mock.id = koc_id
            koc_mock.phase_status = {"phase_1": "passed"}
            mock_get.return_value = koc_mock
            
            # Pretend we are using CDP mode so session file check is skipped
            mock_settings.GOOGLE_FLOW_CDP_URL = "http://localhost:9222"
            
            response = await ac.post(f"/api/v1/visual/{koc_id}/face/generate", json={"count": 8})
            
        assert response.status_code == 202
        assert response.json()["task_id"] == "test-face-task-id"
        mock_prompt_gen.assert_called_once()
        
        # Clean up
        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_face_generate_requires_phase_1_passed(valid_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        create_res = await ac.post("/api/v1/kocs/", json=valid_payload)
        koc_id = create_res.json()["id"]

        # Mock KOC to return a state where phase_1 has NOT passed
        with patch("app.koc_studio.services.koc_service.KOCService.get_koc_or_404") as mock_get, \
             patch("app.koc_studio.api.v1.visual_router.settings") as mock_settings:
            
            koc_mock = MagicMock()
            koc_mock.id = koc_id
            koc_mock.phase_status = {"phase_1": "failed"} # Or not "passed"
            mock_get.return_value = koc_mock
            
            mock_settings.GOOGLE_FLOW_CDP_URL = "http://localhost:9222"
            
            response = await ac.post(f"/api/v1/visual/{koc_id}/face/generate", json={"count": 8})
            
        assert response.status_code == 400
        assert "Phase 1" in response.json()["detail"]

        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_confirm_face_requires_valid_file(valid_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        create_res = await ac.post("/api/v1/kocs/", json=valid_payload)
        koc_id = create_res.json()["id"]

        # Confirming a candidate file that does not exist should fail with 404
        response = await ac.post(
            f"/api/v1/visual/{koc_id}/face/confirm",
            json={"selected_filename": "non_existent.png", "face_description": "Beautiful Asian face"}
        )
        assert response.status_code == 404

        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_build_pack_requires_all_subphases(valid_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        create_res = await ac.post("/api/v1/kocs/", json=valid_payload)
        koc_id = create_res.json()["id"]

        # Pack assembly before sub-phases 2a-2d are passed should fail with 400
        response = await ac.post(f"/api/v1/visual/{koc_id}/build-pack", json={"force_rebuild": True})
        assert response.status_code == 400
        assert "chưa passed" in response.json()["detail"]

        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_build_pack_success_updates_phase_2(valid_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        create_res = await ac.post("/api/v1/kocs/", json=valid_payload)
        koc_id = create_res.json()["id"]

        # Construct a valid Pydantic model for response validation
        mock_pack = VisualIdentityPack(
            koc_id=koc_id,
            face_reference="faces/ref.png",
            character_seed_prompt="A beautiful woman...",
            negative_prompt="deformed...",
            body_references={"full_body": "full.png", "waist_up": "waist.png", "close_up": "close.png"},
            angle_pack={"front": "front.png", "3q_left": "3q.png", "3q_right": "3q.png", "side_left": "side.png", "holding_product": "hold.png", "presenting": "pres.png"},
            expression_sheet={"neutral": "neutral.png", "smile": "smile.png", "speaking": "speak.png", "sincere": "sincere.png"},
            consistency_report={"results": [], "summary": {}},
            overall_consistency_score=0.88,
            pack_status="passed",
            created_at=datetime.utcnow()
        )

        # Mock CharacterSheetService build pack
        with patch("app.koc_studio.api.v1.visual_router.character_sheet_service.build_visual_identity_pack") as mock_build:
            mock_build.return_value = mock_pack

            response = await ac.post(f"/api/v1/visual/{koc_id}/build-pack", json={"force_rebuild": True})
            
        assert response.status_code == 200
        assert response.json()["pack_status"] == "passed"
        assert response.json()["overall_consistency_score"] == 0.88

        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_serve_asset_blocks_path_traversal():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        koc_id = uuid4()
        response = await ac.get(f"/api/v1/visual/{koc_id}/assets/faces/../../.env")
        # Accept either 400 (bad request check) or 404 (routing normalization results in non-matching route)
        assert response.status_code in [400, 404]
