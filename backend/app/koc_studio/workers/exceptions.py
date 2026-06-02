class SessionExpiredError(Exception):
    """Google session expired error requiring re-running manual login auth generator."""
    pass

class ElementNotFoundError(Exception):
    """Raised when critical DOM selector elements are missing or failed to resolve."""
    pass

class ImageGenerationError(Exception):
    """Custom wrapper for failures occurring during the Playwright execution sequence."""
    pass
