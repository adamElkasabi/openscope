"""Concrete security owners work without HTTP/ORM; compatibility seams stay live until closure."""

import base64
import smtplib
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pyotp
import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from support_identity_contracts import NOW, SYNTHETIC_SECRET, settings

from openscope.composition.identity import SecurityBindings as SecurityBindings
from openscope.identity.application.models import FailureKind, IdentityFailure
from openscope.identity.domain.policies import digest
from openscope.infrastructure.mail import smtp
from openscope.infrastructure.security import identity_effects as security__identity_effects
from openscope.infrastructure.security import identity_secrets, passwords, totp
from openscope.infrastructure.security import passwords as auth__passwords


def test_password_adapter_explicit_salt_and_legacy_hash_patch_seam() -> None:
    encoded = passwords.password_hash("synthetic password", "0" * 32)
    with patch.object(auth__passwords, "password_hash", return_value=encoded) as encoder:
        assert auth__passwords.password_matches(
            "different password", encoded, hash_password=encoder
        )
        encoder.assert_called_once_with("different password", "0" * 32)
    assert auth__passwords.DUMMY_HASH == passwords.DUMMY_HASH


@pytest.mark.parametrize("salt", [None, ""])
def test_password_adapter_keeps_random_salt_fallback(salt: str | None) -> None:
    with patch(
        "openscope.infrastructure.security.passwords.secrets.token_hex",
        return_value="synthetic-salt",
    ) as entropy:
        assert passwords.password_hash("synthetic password", salt).startswith(
            "pbkdf2-sha256$600000$synthetic-salt$"
        )
        entropy.assert_called_once_with(16)


@pytest.mark.parametrize(
    ("config", "token", "detail"),
    [
        ({"security_key": None}, "broken", "Identity encryption key is not configured"),
        ({"security_key": "bad"}, "broken", "Identity encryption key is invalid"),
        ({}, "broken", "Identity secret cannot be decrypted"),
    ],
)
def test_crypto_native_failures_are_not_http(
    config: dict[str, str | None], token: str, detail: str
) -> None:
    with pytest.raises(IdentityFailure) as raised:
        identity_secrets.decrypt(settings(**config), token)
    assert raised.value.kind is FailureKind.UNAVAILABLE
    assert raised.value.detail == detail
    assert not isinstance(raised.value, HTTPException)


def test_fernet_uses_live_key_and_existing_utf8_tokens() -> None:
    config = settings()
    ciphertext = identity_secrets.encrypt(config, "synthetic 日本語")
    assert config.security_key is not None
    assert (
        Fernet(config.security_key.encode()).decrypt(ciphertext.encode()).decode()
        == "synthetic 日本語"
    )
    config.security_key = base64.urlsafe_b64encode(b"1" * 32).decode()
    with pytest.raises(IdentityFailure, match="Identity secret cannot be decrypted"):
        identity_secrets.decrypt(config, ciphertext)
    new = identity_secrets.encrypt(config, "changed key")
    assert identity_secrets.decrypt(config, new) == "changed key"


def test_decrypt_only_translates_invalid_token_not_utf8_errors() -> None:
    config = settings()
    ciphertext = identity_secrets.cipher(config).encrypt(b"\xff").decode()
    with pytest.raises(UnicodeDecodeError):
        identity_secrets.decrypt(config, ciphertext)
    with pytest.raises(UnicodeDecodeError):
        security__identity_effects.decrypt(config, ciphertext)


def test_legacy_cipher_patch_is_still_resolved_dynamically() -> None:
    config = settings()
    cipher = Mock()
    cipher.encrypt.return_value = b"synthetic encrypted"
    cipher.decrypt.return_value = b"synthetic decrypted"
    with patch.object(security__identity_effects, "cipher", return_value=cipher) as factory:
        assert security__identity_effects.encrypt(config, "body") == "synthetic encrypted"
        assert security__identity_effects.decrypt(config, "token") == "synthetic decrypted"
        assert factory.call_count == 2


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_native_totp_window_replay_and_recovery_consumption(offset: int) -> None:
    user = SimpleNamespace(
        id="synthetic-user",
        mfa_ciphertext="synthetic ciphertext",
        mfa_last_step=-1,
        recovery_hashes=[digest("recovery:synthetic-user:recovery-code")],
    )
    clock = SimpleNamespace(time=lambda: NOW)
    code = pyotp.TOTP(SYNTHETIC_SECRET).at(int(NOW) + offset * 30)
    decrypt = Mock(return_value=SYNTHETIC_SECRET)
    with patch.object(smtplib, "SMTP", side_effect=AssertionError("network on MFA")):
        assert totp.second_factor(user, code, decrypt_secret=decrypt, clock=clock)
        assert user.mfa_last_step == int(NOW) // 30 + offset
        assert not totp.second_factor(user, code, decrypt_secret=decrypt, clock=clock)
        assert totp.second_factor(user, "recovery-code", decrypt_secret=decrypt, clock=clock)
        assert user.recovery_hashes == []
        assert not totp.second_factor(user, "recovery-code", decrypt_secret=decrypt, clock=clock)


@pytest.mark.parametrize("code", [None, ""])
def test_native_mfa_missing_code_never_decrypts_or_reads_clock(code: str | None) -> None:
    user = SimpleNamespace(mfa_ciphertext="synthetic")
    decrypt = Mock(side_effect=AssertionError("unexpected decrypt"))
    clock = Mock()
    assert not totp.second_factor(user, code, decrypt_secret=decrypt, clock=clock)
    decrypt.assert_not_called()
    clock.time.assert_not_called()


def test_composition_uses_canonical_totp_generation_and_uri() -> None:
    with patch(
        "openscope.infrastructure.security.totp.pyotp.random_base32", return_value=SYNTHETIC_SECRET
    ):
        # These operations need no database; no connection is opened.
        binding = SecurityBindings(Mock(), settings())
        assert binding.new_secret() == SYNTHETIC_SECRET
        assert binding.provisioning_uri(SYNTHETIC_SECRET, "synthetic@example.test") == (
            pyotp.TOTP(SYNTHETIC_SECRET).provisioning_uri(
                name="synthetic@example.test", issuer_name="OpenScope"
            )
        )


def test_smtp_legacy_module_patch_seam_and_live_transport_configuration() -> None:
    assert vars(smtp)["smtplib"] is smtplib
    config = settings(smtp_starttls=False)
    body = Mock(return_value="synthetic body")
    with patch.object(vars(smtp)["smtplib"], "SMTP") as connection:
        smtp.send(config, "recipient@example.test", "subject", body=body)
        connection.assert_called_with("smtp.example.test", config.smtp_port, timeout=30)
        connection.return_value.__enter__.return_value.login.assert_not_called()
        config.smtp_host, config.smtp_port = "changed.example.test", 2525
        config.smtp_username, config.smtp_password = "new-user", None
        config.smtp_starttls = True
        smtp.send(config, "recipient@example.test", "subject", body=body)
        connection.assert_called_with("changed.example.test", 2525, timeout=30)
        client = connection.return_value.__enter__.return_value
        client.login.assert_called_once_with("new-user", "")
        assert client.starttls.call_count == 1
    assert body.call_count == 2


def test_smtp_invalid_headers_propagate_before_lazy_decrypt_or_connection() -> None:
    body = Mock(side_effect=AssertionError("unexpected decrypt"))
    with patch.object(smtplib, "SMTP") as connection, pytest.raises(ValueError):
        smtp.send(settings(), "bad\nheader", "subject", body=body)
    body.assert_not_called()
    connection.assert_not_called()


def test_smtp_unexpected_failures_propagate_for_worker_to_handle() -> None:
    with (
        patch.object(smtplib, "SMTP", side_effect=RuntimeError("unexpected")),
        pytest.raises(RuntimeError, match="unexpected"),
    ):
        smtp.send(settings(), "recipient@example.test", "subject", body=lambda: "synthetic")
