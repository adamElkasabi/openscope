"""Identity HTTP commands/projections; context construction and security effects are injected."""

from collections.abc import Callable
from typing import Any, Protocol

from fastapi import APIRouter, Request, Response

from openscope.identity.application import commands, enrollment, provisioning, recovery
from openscope.identity.application import sessions as session_use_cases
from openscope.identity.application.models import IdentityContext
from openscope.identity.application.ports import Cookies
from openscope.interfaces.api.error_mapping import identity_errors
from openscope.interfaces.api.middleware.authentication import COOKIE
from openscope.interfaces.api.schemas.identity import ChangePassword as ChangePassword
from openscope.interfaces.api.schemas.identity import CodeIn as CodeIn
from openscope.interfaces.api.schemas.identity import Credentials as Credentials
from openscope.interfaces.api.schemas.identity import EmailIn as EmailIn
from openscope.interfaces.api.schemas.identity import InviteIn as InviteIn
from openscope.interfaces.api.schemas.identity import MemberIn as MemberIn
from openscope.interfaces.api.schemas.identity import PasswordIn as PasswordIn
from openscope.interfaces.api.schemas.identity import Register as Register
from openscope.interfaces.api.schemas.identity import ResetIn as ResetIn
from openscope.interfaces.api.schemas.identity import TokenIn as TokenIn


class IdentityRouteSettings(Protocol):
    """Only configuration fields rendered by the identity status endpoint."""

    auth_enabled: bool
    registration_enabled: bool
    require_mfa: bool
    smtp_host: str | None
    mail_from: str | None


def router(
    deps: IdentityContext,
    settings: IdentityRouteSettings,
    cookies: Callable[[Response], Cookies],
    isolation: Callable[[], str],
) -> APIRouter:
    """Build identity endpoints over existing application context and live HTTP effects."""
    api = APIRouter(prefix="/api/auth", tags=["authentication"])

    @api.post("/register", status_code=201)
    def register(body: Register, response: Response) -> dict[str, Any]:
        with identity_errors():
            return provisioning.register(
                deps,
                commands.Registration(**body.model_dump()),
                cookies(response),
            )

    @api.post("/login")
    def login(body: Credentials, response: Response, request: Request) -> dict[str, Any]:
        with identity_errors():
            return session_use_cases.login(
                deps,
                commands.Credentials(**body.model_dump()),
                cookies(response),
                request.cookies.get(COOKIE),
            )

    @api.get("/me")
    def me(request: Request) -> dict[str, Any]:
        return {
            "auth_enabled": settings.auth_enabled,
            "user": request.state.user,
            "registration_enabled": settings.registration_enabled,
            "require_mfa": settings.require_mfa,
            "mfa_authenticated": request.state.mfa_authenticated,
            "email_delivery_configured": bool(settings.smtp_host and settings.mail_from),
            "database_isolation": isolation(),
        }

    @api.post("/logout", status_code=204)
    def logout(request: Request, response: Response) -> None:
        with identity_errors():
            session_use_cases.logout(deps, request.cookies.get(COOKIE), cookies(response))

    @api.get("/members")
    def members(request: Request) -> list[dict[str, Any]]:
        with identity_errors():
            return provisioning.members(deps, request.state.user)

    @api.post("/members", status_code=201)
    def add_member(body: MemberIn, request: Request) -> dict[str, Any]:
        # Compatibility path, still restricted to admins. Verified deployments send activation.
        with identity_errors():
            return provisioning.add_member(
                deps, commands.Member(**body.model_dump()), request.state.user
            )

    @api.post("/invitations", status_code=201)
    def invite_member(body: InviteIn, request: Request) -> dict[str, str]:
        with identity_errors():
            return provisioning.invite_member(
                deps, commands.Invitation(**body.model_dump()), request.state.user
            )

    @api.post("/members/{user_id}/disable", status_code=204)
    def disable_member(user_id: str, request: Request) -> None:
        with identity_errors():
            provisioning.disable_member(deps, user_id, request.state.user)

    @api.post("/mfa/setup")
    def mfa_setup(body: PasswordIn, request: Request) -> dict[str, str]:
        with identity_errors():
            return enrollment.mfa_setup(
                deps, commands.PasswordChallenge(**body.model_dump()), request.state.user
            )

    @api.post("/mfa/confirm")
    def mfa_confirm(body: CodeIn, request: Request, response: Response) -> dict[str, Any]:
        with identity_errors():
            return enrollment.mfa_confirm(
                deps,
                commands.Code(**body.model_dump()),
                request.state.user,
                cookies(response),
            )

    @api.post("/mfa/disable")
    def mfa_disable(body: PasswordIn, request: Request, response: Response) -> dict[str, Any]:
        with identity_errors():
            return enrollment.mfa_disable(
                deps,
                commands.PasswordChallenge(**body.model_dump()),
                request.state.user,
                cookies(response),
            )

    @api.post("/password")
    def change_password(
        body: ChangePassword, request: Request, response: Response
    ) -> dict[str, Any]:
        with identity_errors():
            return enrollment.change_password(
                deps,
                commands.PasswordChange(**body.model_dump()),
                request.state.user,
                cookies(response),
            )

    @api.post("/recovery/request", status_code=202)
    def recovery_request(body: EmailIn) -> dict[str, str]:
        with identity_errors():
            return recovery.recovery_request(deps, commands.Email(**body.model_dump()))

    @api.post("/verification/request", status_code=202)
    def verification_request(body: EmailIn) -> dict[str, str]:
        with identity_errors():
            return recovery.verification_request(deps, commands.Email(**body.model_dump()))

    @api.post("/verification/complete")
    def verification_complete(body: TokenIn) -> dict[str, str]:
        with identity_errors():
            return recovery.verification_complete(deps, commands.Token(**body.model_dump()))

    @api.post("/recovery/complete")
    def recovery_complete(body: ResetIn) -> dict[str, str]:
        with identity_errors():
            return recovery.recovery_complete(deps, commands.Reset(**body.model_dump()))

    @api.post("/activate")
    def activate(body: ResetIn) -> dict[str, str]:
        with identity_errors():
            return recovery.activate(deps, commands.Reset(**body.model_dump()))

    @api.get("/sessions")
    def sessions(request: Request) -> list[dict[str, Any]]:
        with identity_errors():
            return session_use_cases.sessions(
                deps, request.state.user, request.cookies.get(COOKIE, "")
            )

    @api.post("/sessions/revoke", status_code=204)
    def revoke_all(request: Request, response: Response) -> None:
        with identity_errors():
            session_use_cases.revoke_all(deps, request.state.user, cookies(response))

    @api.get("/events")
    def events(request: Request) -> list[dict[str, Any]]:
        with identity_errors():
            return session_use_cases.events(deps, request.state.user)

    return api
