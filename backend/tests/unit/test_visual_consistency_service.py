import pytest
from pathlib import Path
from PIL import Image
from unittest.mock import MagicMock

from app.koc_studio.services.visual_consistency_service import VisualConsistencyService, build_negative_prompt
from app.koc_studio.models.koc_profile import KOCProfile

@pytest.fixture
def mock_koc_profile():
    koc = MagicMock(spec=KOCProfile)
    koc.gender = "female"
    koc.age_range = "age_18_24"
    return koc

@pytest.fixture
def sample_images(tmp_path):
    # Create two temporary images for testing
    img1_path = tmp_path / "img1.png"
    img2_path = tmp_path / "img2.png"
    
    # White image
    Image.new("RGB", (100, 100), color="white").save(img1_path)
    # Black image
    Image.new("RGB", (100, 100), color="black").save(img2_path)
    
    return img1_path, img2_path

def test_compute_similarity_identical_images(sample_images):
    img1, _ = sample_images
    service = VisualConsistencyService()
    
    # Check similarity of identical image
    emb1 = service.compute_image_embedding(img1)
    emb2 = service.compute_image_embedding(img1)
    
    similarity = service.compute_similarity(emb1, emb2)
    assert similarity == pytest.approx(1.0, rel=1e-2)

def test_compute_similarity_different_images(sample_images):
    img1, img2 = sample_images
    service = VisualConsistencyService()
    
    emb1 = service.compute_image_embedding(img1)
    emb2 = service.compute_image_embedding(img2)
    
    similarity = service.compute_similarity(emb1, emb2)
    # White and black images should have low similarity
    assert similarity < 0.9

def test_consistency_batch_pass_threshold(sample_images):
    img1, _ = sample_images
    service = VisualConsistencyService()
    
    results = service.check_consistency_batch(img1, [img1, img1])
    # The async wrapper in tests isn't required if we run it directly or mock it
    import asyncio
    loop = asyncio.get_event_loop()
    res = loop.run_until_complete(results)
    
    assert len(res) == 2
    assert all(r["status"] == "pass" for r in res)

def test_consistency_batch_fail_threshold(sample_images):
    img1, img2 = sample_images
    service = VisualConsistencyService()
    
    results = service.check_consistency_batch(img1, [img2])
    import asyncio
    loop = asyncio.get_event_loop()
    res = loop.run_until_complete(results)
    
    assert len(res) == 1
    assert res[0]["status"] == "fail"

def test_overall_pack_status_passes_when_no_fails():
    service = VisualConsistencyService()
    results = [
        {"filename": "img1.png", "score": 0.90, "status": "pass", "message": ""},
        {"filename": "img2.png", "score": 0.86, "status": "pass", "message": ""}
    ]
    summary = service.get_overall_pack_status(results)
    assert summary["passed"] is True
    assert summary["avg_score"] == 0.88

def test_overall_pack_status_fails_with_any_fail():
    service = VisualConsistencyService()
    results = [
        {"filename": "img1.png", "score": 0.90, "status": "pass", "message": ""},
        {"filename": "img2.png", "score": 0.70, "status": "fail", "message": ""}
    ]
    summary = service.get_overall_pack_status(results)
    assert summary["passed"] is False
    assert len(summary["failed_files"]) == 1

def test_negative_prompt_includes_gender_specific(mock_koc_profile):
    mock_koc_profile.gender = "female"
    neg = build_negative_prompt(mock_koc_profile)
    assert "beard" in neg
    assert "masculine" in neg

def test_negative_prompt_includes_age_specific(mock_koc_profile):
    mock_koc_profile.age_range = "age_18_24"
    neg = build_negative_prompt(mock_koc_profile)
    assert "old" in neg
    assert "wrinkles" in neg
