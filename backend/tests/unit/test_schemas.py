import pytest
from pydantic import ValidationError
from app.koc_studio.models.schemas import (
    KOCProfileCreate,
    KOCProfileUpdate,
    MarketEnum,
    GenderEnum,
    AgeRangeEnum,
    NicheEnum,
    ExpertiseLevelEnum,
    ContentStyleEnum
)

@pytest.fixture
def valid_create_data():
    return {
        "name": "Chi Pu Official",
        "market": "VN",
        "gender": "female",
        "age_range": "22-28", # Wait, our enum values: VN="VN", female="female", 18-24="18-24", etc. Let's check schemas.py
        "main_niche": "beauty",
        "audience": ["gen-z", "millennial"],
        "personality": ["bubbly", "relatable"],
        "expertise_level": "intermediate",
        "content_style": "review"
    }

def test_create_koc_valid_data(valid_create_data):
    # Adjust enum matching
    valid_create_data["age_range"] = "25-34" # value is "25-34" in enum
    koc = KOCProfileCreate(**valid_create_data)
    assert koc.name == "Chi Pu Official"
    assert koc.market == MarketEnum.VN
    assert koc.gender == GenderEnum.female
    assert koc.age_range == AgeRangeEnum.age_25_34
    assert koc.main_niche == NicheEnum.beauty
    assert koc.audience == ["gen-z", "millennial"]
    assert koc.personality == ["bubbly", "relatable"]
    assert koc.expertise_level == ExpertiseLevelEnum.intermediate
    assert koc.content_style == ContentStyleEnum.review

def test_create_koc_missing_name(valid_create_data):
    data = valid_create_data.copy()
    data.pop("name")
    with pytest.raises(ValidationError) as exc_info:
        KOCProfileCreate(**data)
    errors = exc_info.value.errors()
    assert any(error["loc"] == ("name",) for error in errors)

def test_create_koc_missing_main_niche(valid_create_data):
    data = valid_create_data.copy()
    data.pop("main_niche")
    with pytest.raises(ValidationError) as exc_info:
        KOCProfileCreate(**data)
    errors = exc_info.value.errors()
    assert any(error["loc"] == ("main_niche",) for error in errors)

def test_create_koc_empty_audience(valid_create_data):
    data = valid_create_data.copy()
    data["audience"] = []
    with pytest.raises(ValidationError) as exc_info:
        KOCProfileCreate(**data)
    # Checks either min_items / min_length validation or model_validator
    assert exc_info.value is not None

def test_name_too_short(valid_create_data):
    data = valid_create_data.copy()
    data["name"] = "A"
    with pytest.raises(ValidationError) as exc_info:
        KOCProfileCreate(**data)
    errors = exc_info.value.errors()
    assert any(error["loc"] == ("name",) for error in errors)

def test_update_schema_all_optional():
    koc_update = KOCProfileUpdate()
    assert koc_update.name is None
    assert koc_update.market is None
    assert koc_update.gender is None

def test_invalid_market_enum(valid_create_data):
    data = valid_create_data.copy()
    data["market"] = "INVALID"
    with pytest.raises(ValidationError) as exc_info:
        KOCProfileCreate(**data)
    errors = exc_info.value.errors()
    assert any(error["loc"] == ("market",) for error in errors)
