"""Concrete pyotp creation and transaction-scoped MFA verification; no network or ORM."""

import time
from collections.abc import Callable

import pyotp

from openscope.identity.application.ports import User
from openscope.identity.domain.policies import consume_recovery_code, matching_totp_step
from openscope.identity.domain.ports import Clock


def second_factor(
    user: User, code: str | None, *, decrypt_secret: Callable[[str], str], clock: Clock = time
) -> bool:
    """Consume one TOTP time step or one recovery code. User version guards races."""
    if not user.mfa_ciphertext or not code:
        return False
    code = code.strip().replace(" ", "")
    secret = decrypt_secret(user.mfa_ciphertext)
    if len(code) == 6 and code.isdigit():
        totp = pyotp.TOTP(secret)
        step = matching_totp_step(code, user.mfa_last_step, clock=clock, totp=totp)
        if step is not None:
            user.mfa_last_step = step
            return True
    remaining = consume_recovery_code(user.id, code, user.recovery_hashes)
    if remaining is not None:
        user.recovery_hashes = remaining
        return True
    return False


def new_secret() -> str:
    """Generate the existing pyotp authenticator secret."""
    return pyotp.random_base32()


def provisioning_uri(secret: str, email: str) -> str:
    """Retain the original account name and issuer."""
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="OpenScope")
