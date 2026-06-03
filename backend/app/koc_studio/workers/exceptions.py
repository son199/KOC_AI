class SessionExpiredError(Exception):
    """Google session expired error requiring re-running manual login auth generator."""
    pass

class ElementNotFoundError(Exception):
    """Raised when critical DOM selector elements are missing or failed to resolve."""
    pass

class ImageGenerationError(Exception):
    """Custom wrapper for failures occurring during the Playwright execution sequence."""
    pass

class VoiceSynthesisError(Exception):
    """OmniVoice API thất bại hoặc audio không hợp lệ."""
    pass

class VoiceConfigError(Exception):
    """Speaking style hoặc voice config không hợp lệ."""
    pass

class VoiceAssetNotFoundError(Exception):
    """File audio không tồn tại."""
    pass
