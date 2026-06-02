import pytest
from unittest.mock import patch, MagicMock
from httpx import AsyncClient, ASGITransport
from app.main import app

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

@patch("app.koc_studio.workers.google_labs_worker.generate_koc_visuals.delay")
@pytest.mark.asyncio
async def test_generate_endpoint_returns_task_id_immediately(mock_delay, valid_payload):
    # Mock celery task response
    mock_task = MagicMock()
    mock_task.id = "test-celery-task-id-12345"
    mock_delay.return_value = mock_task

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Create a new profile
        create_res = await ac.post("/api/v1/kocs/", json=valid_payload)
        koc_id = create_res.json()["id"]

        with patch("app.koc_studio.services.visual_prompt_service.VisualPromptService.generate_batch_prompts", return_value=["prompt_text"]):
            response = await ac.post(f"/api/v1/visual/{koc_id}/generate", json={"count": 1})
            
        assert response.status_code == 202
        res_data = response.json()
        assert res_data["task_id"] == "test-celery-task-id-12345"
        assert res_data["koc_id"] == koc_id
        
        # Clean up
        await ac.delete(f"/api/v1/kocs/{koc_id}")

@pytest.mark.asyncio
async def test_task_status_pending():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        with patch("app.koc_studio.api.v1.visual_router.celery_app.AsyncResult") as mock_result:
            mock_res_instance = MagicMock()
            mock_res_instance.state = "PENDING"
            mock_result.return_value = mock_res_instance

            response = await ac.get("/api/v1/visual/00000000-0000-0000-0000-000000000000/status/some-task-id")
            
        assert response.status_code == 200
        assert response.json()["status"] == "PENDING"
