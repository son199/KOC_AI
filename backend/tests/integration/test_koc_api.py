import pytest
from uuid import UUID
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

@pytest.mark.asyncio
async def test_create_koc_success(valid_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post("/api/v1/kocs/", json=valid_payload)
    
    assert response.status_code == 201
    res_data = response.json()
    assert "id" in res_data
    assert res_data["name"] == valid_payload["name"]
    assert res_data["phase_status"]["phase_1"] == "passed"

@pytest.mark.asyncio
async def test_create_koc_validation_error(valid_payload):
    payload = valid_payload.copy()
    payload.pop("name")
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.post("/api/v1/kocs/", json=payload)
        
    assert response.status_code == 422
    res_data = response.json()
    assert "errors" in res_data

@pytest.mark.asyncio
async def test_get_koc_not_found():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/api/v1/kocs/00000000-0000-0000-0000-000000000000")
        
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_full_crud_lifecycle(valid_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. Create
        create_res = await ac.post("/api/v1/kocs/", json=valid_payload)
        assert create_res.status_code == 201
        koc_id = create_res.json()["id"]
        
        # 2. Get
        get_res = await ac.get(f"/api/v1/kocs/{koc_id}")
        assert get_res.status_code == 200
        assert get_res.json()["name"] == valid_payload["name"]
        
        # 3. Update (Patch)
        update_payload = {"name": "Linh Beauty Vlog"}
        patch_res = await ac.patch(f"/api/v1/kocs/{koc_id}", json=update_payload)
        assert patch_res.status_code == 200
        assert patch_res.json()["name"] == "Linh Beauty Vlog"
        
        # 4. Delete
        delete_res = await ac.delete(f"/api/v1/kocs/{koc_id}")
        assert delete_res.status_code == 200
        
        # 5. Verify deleted
        get_again_res = await ac.get(f"/api/v1/kocs/{koc_id}")
        assert get_again_res.status_code == 404

@pytest.mark.asyncio
async def test_readiness_check_incomplete(valid_payload):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Create a new profile
        create_res = await ac.post("/api/v1/kocs/", json=valid_payload)
        assert create_res.status_code == 201
        koc_id = create_res.json()["id"]
        
        # Check readiness
        check_res = await ac.get(f"/api/v1/kocs/{koc_id}/readiness-check")
        assert check_res.status_code == 200
        check_data = check_res.json()
        
        assert check_data["ready"] is False
        assert any("portrait.png" in item for item in check_data["missing_items"])
        
        # Clean up
        await ac.delete(f"/api/v1/kocs/{koc_id}")
