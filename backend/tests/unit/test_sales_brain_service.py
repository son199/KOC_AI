import json
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from app.koc_studio.services.sales_brain_service import (
    SalesBrainService,
    SalesBrainError,
)
from app.koc_studio.models.schemas import SalesBrain


def _build_valid_sales_brain_dict() -> dict:
    """Helper: build a minimal but valid Sales Brain dictionary."""
    return {
        "niche": "beauty",
        "target_audience": ["gen-z", "millennials", "mothers"],
        "buyer_pains": [
            {"pain": f"Pain {i}", "intensity": "medium", "emotional_trigger": f"Trigger {i}", "content_angle": f"Angle {i}"}
            for i in range(5)
        ],
        "objections": [
            {"objection": f"Objection {i}", "response_strategy": f"Strategy {i}", "safe_phrase": f"Phrase {i}"}
            for i in range(5)
        ],
        "hook_patterns": [
            {"hook_type": ht, "template": f"Template for {ht}", "example": f"Example for {ht}", "risk_level": "low"}
            for ht in ["pain_first", "curiosity_gap", "mistake_warning", "before_after_soft",
                        "myth_busting", "social_context", "problem_solution", "pain_first"]
        ],
        "trust_rules": [
            {"trust_type": tt, "rule": f"Rule for {tt}", "example_phrase": f"Phrase for {tt}"}
            for tt in ["honest_limitation", "personal_experience", "use_case_fit", "comparison", "evidence_reference"]
        ],
        "cta_patterns": [
            {"cta_type": ct, "template": f"Template {ct}", "when_to_use": f"When {ct}", "avoid_when": f"Avoid {ct}"}
            for ct in ["soft", "direct", "urgent", "educational", "deal_based"]
        ],
        "banned_claims": ["100% guaranteed results", "Doctor approved"],
        "safe_claim_guidelines": ["Use hedging language", "Reference user reviews"],
    }


def test_sales_brain_pydantic_validates_valid_data():
    """Test that a valid Sales Brain dict passes Pydantic validation."""
    data = _build_valid_sales_brain_dict()
    brain = SalesBrain.model_validate(data)
    assert brain.niche == "beauty"
    assert len(brain.buyer_pains) == 5
    assert len(brain.hook_patterns) == 8
    assert len(brain.cta_patterns) == 5


def test_sales_brain_valid_minimum_counts():
    """Test that validate_sales_brain passes with sufficient counts."""
    data = _build_valid_sales_brain_dict()
    brain = SalesBrain.model_validate(data)
    service = SalesBrainService()
    issues = service.validate_sales_brain(brain, niche="beauty", strict_compliance=True)

    # Should have no critical issues with valid minimum counts
    critical_issues = [i for i in issues if "CRITICAL" in i]
    assert len(critical_issues) == 0


def test_sales_brain_rejects_empty_banned_claims_for_health():
    """Test that health niche with empty banned_claims triggers a CRITICAL issue."""
    data = _build_valid_sales_brain_dict()
    data["banned_claims"] = []
    brain = SalesBrain.model_validate(data)
    service = SalesBrainService()
    issues = service.validate_sales_brain(brain, niche="health", strict_compliance=True)

    assert any("CRITICAL" in issue and "banned_claims" in issue for issue in issues)


def test_sales_brain_rejects_fake_proof_hook():
    """Test that hooks with unsubstantiated claims like 'thousands of people' are flagged."""
    data = _build_valid_sales_brain_dict()
    data["hook_patterns"][0]["template"] = "Thousands of people already bought this"
    data["hook_patterns"][0]["example"] = "100% guaranteed amazing results"
    brain = SalesBrain.model_validate(data)
    service = SalesBrainService()
    issues = service.validate_sales_brain(brain, niche="beauty", strict_compliance=True)

    # Should flag the fake proof phrases
    fake_proof_issues = [i for i in issues if "unsubstantiated" in i.lower() or "thousands of people" in i.lower()]
    assert len(fake_proof_issues) > 0


def test_sales_brain_cta_diversity_warning():
    """Test that having only urgent/deal CTAs triggers a diversity warning."""
    data = _build_valid_sales_brain_dict()
    # Override all CTAs to be urgent or deal_based only
    data["cta_patterns"] = [
        {"cta_type": "urgent", "template": "Buy now!", "when_to_use": "Always", "avoid_when": "Never"},
        {"cta_type": "deal_based", "template": "50% off!", "when_to_use": "Sales", "avoid_when": "Regular"},
        {"cta_type": "urgent", "template": "Limited time!", "when_to_use": "Flash", "avoid_when": "Slow"},
        {"cta_type": "deal_based", "template": "Free shipping!", "when_to_use": "Orders", "avoid_when": "Small"},
        {"cta_type": "urgent", "template": "Last chance!", "when_to_use": "End", "avoid_when": "Start"},
    ]
    brain = SalesBrain.model_validate(data)
    service = SalesBrainService()
    issues = service.validate_sales_brain(brain)

    assert any("diversity" in issue.lower() for issue in issues)


def test_sales_brain_too_few_buyer_pains():
    """Test that having too few buyer_pains is flagged."""
    data = _build_valid_sales_brain_dict()
    data["buyer_pains"] = data["buyer_pains"][:2]  # Only 2
    brain = SalesBrain.model_validate(data)
    service = SalesBrainService()
    issues = service.validate_sales_brain(brain)

    assert any("buyer_pains" in issue and "min: 5" in issue for issue in issues)


def test_sales_brain_high_risk_hooks_warning():
    """Test that too many high-risk hooks triggers a warning."""
    data = _build_valid_sales_brain_dict()
    for hook in data["hook_patterns"]:
        hook["risk_level"] = "high"
    brain = SalesBrain.model_validate(data)
    service = SalesBrainService()
    issues = service.validate_sales_brain(brain)

    assert any("high-risk hooks" in issue.lower() for issue in issues)
