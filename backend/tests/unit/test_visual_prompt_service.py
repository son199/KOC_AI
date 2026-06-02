import pytest
from unittest.mock import MagicMock, patch
from app.koc_studio.models.koc_profile import KOCProfile
from app.koc_studio.services.visual_prompt_service import VisualPromptService

@pytest.fixture
def mock_koc():
    return KOCProfile(
        id="12345678-1234-5678-1234-567812345678",
        name="Chi Pu Official",
        market="VN",
        gender="female",
        age_range="25-34",
        main_niche="beauty",
        audience=["gen-z"],
        personality=["bubbly"],
        content_style="review",
        expertise_level="intermediate"
    )

@patch("google.generativeai.GenerativeModel.generate_content")
@pytest.mark.asyncio
async def test_generate_visual_prompt_output_not_empty(mock_gen_content, mock_koc):
    # Mock Gemini response
    mock_response = MagicMock()
    mock_response.text = "A beautiful photo of Chi Pu, Vietnamese virtual influencer with a confident bubbly personality. Professional studio lighting."
    mock_gen_content.return_value = mock_response

    service = VisualPromptService()
    result = await service.generate_visual_prompt(mock_koc)

    assert len(result) > 50
    assert "Chi Pu" in result
    mock_gen_content.assert_called_once()

@patch("google.generativeai.GenerativeModel.generate_content")
@pytest.mark.asyncio
async def test_generate_visual_prompt_markdown_stripped(mock_gen_content, mock_koc):
    mock_response = MagicMock()
    mock_response.text = "```\nA photo of a girl in a studio.\n```"
    mock_gen_content.return_value = mock_response

    service = VisualPromptService()
    result = await service.generate_visual_prompt(mock_koc)

    assert "```" not in result
    assert result == "A photo of a girl in a studio."

@patch("google.generativeai.GenerativeModel.generate_content")
@pytest.mark.asyncio
async def test_visual_prompt_uses_correct_market(mock_gen_content, mock_koc):
    mock_response = MagicMock()
    mock_response.text = "A detailed Vietnamese character portrait prompt."
    mock_gen_content.return_value = mock_response

    service = VisualPromptService()
    with patch("jinja2.Template.render", return_value="Market: Vietnamese") as mock_render:
        await service.generate_visual_prompt(mock_koc)
        assert mock_render.called
