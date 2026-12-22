"""HTTP session-cookie effects at the application post-commit boundary."""

from fastapi import Response

from openscope.infrastructure.system.settings import Settings


class ResponseCookies:
    """Write cookie effects at the application's explicit post-commit point."""

    def __init__(self, response: Response, settings: Settings) -> None:
        """Retain the actual response and live secure-cookie configuration."""
        self.response = response
        self.settings = settings

    def set(self, token: str, max_age: int) -> None:
        """Retain the exact HttpOnly/Secure/SameSite/path/max-age attributes."""
        self.response.set_cookie(
            "openscope_session",
            token,
            httponly=True,
            secure=self.settings.cookie_secure,
            samesite="strict",
            max_age=max_age,
            path="/",
        )

    def delete(self) -> None:
        """Retain the exact deletion attributes."""
        self.response.delete_cookie("openscope_session", path="/")
