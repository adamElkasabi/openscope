"""Independent policy assertions using deterministic clock, crypto and mail-config ports."""

from dataclasses import FrozenInstanceError, dataclass, field

import pytest

from openscope.identity.domain.models import ActionMail, RateWindow
from openscope.identity.domain.policies import (
    IdentityConfigurationError,
    action_expiry,
    action_mail,
    action_unavailable,
    consume_recovery_code,
    digest,
    matching_totp_step,
    normalize_email,
    rate_window,
    require_mail_configuration,
)


@dataclass
class Clock:
    now: float = 1800.0
    calls: int = 0

    def time(self) -> float:
        self.calls += 1
        return self.now


@dataclass
class Codes:
    matching_times: set[int]
    calls: list[int] = field(default_factory=list)

    def at(self, for_time: int) -> str:
        self.calls.append(for_time)
        return "123456" if for_time in self.matching_times else "000000"


@dataclass(frozen=True)
class Mail:
    public_url: str | None = "https://identity.example.test/"
    smtp_host: str | None = "smtp.example.test"
    mail_from: str | None = "identity@example.test"


@pytest.mark.parametrize(
    "value, expected",
    [
        (" A@EXAMPLE.Test ", "a@example.test"),
        ("É@EXAMPLE.Test", "é@example.test"),
        ("a+b@example.test", "a+b@example.test"),
    ],
)
def test_email_normalizes_without_inventing_stricter_syntax(value: str, expected: str) -> None:
    assert normalize_email(value) == expected


@pytest.mark.parametrize("value", ["a@example", "a @example.test", "no-at", ""])
def test_email_rejects_existing_invalid_shapes(value: str) -> None:
    with pytest.raises(ValueError, match="^A valid email address is required$"):
        normalize_email(value)


def test_digest_known_utf8_sha256_vector() -> None:
    assert digest("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


@pytest.mark.parametrize(
    "now, expected_bucket", [(599.99, 0), (600.0, 1), (1199.99, 1), (1200.0, 2)]
)
def test_rate_window_boundaries_do_not_round_clock(now: float, expected_bucket: int) -> None:
    actual = rate_window("private-account", now=now)
    assert actual == RateWindow(
        digest(f"private-account:{expected_bucket}"), now + 1200, int(now) % 17 == 0
    )
    assert "private-account" not in actual.key


@pytest.mark.parametrize("now, cleanup", [(1801.99, False), (1802.0, True), (1802.99, True)])
def test_cleanup_trigger_retains_integer_second_modulo(now: float, cleanup: bool) -> None:
    assert rate_window("key", now=now).cleanup_due is cleanup


@pytest.mark.parametrize(
    "last_step, expected, visited",
    [
        (58, 59, [1770]),
        (59, 60, [1800]),
        (60, 61, [1830]),
        (61, None, []),
    ],
)
def test_totp_uses_first_unused_step_and_one_clock_observation(
    last_step: int,
    expected: int | None,
    visited: list[int],
) -> None:
    clock = Clock()
    codes = Codes({1770, 1800, 1830})
    assert matching_totp_step("123456", last_step, clock=clock, totp=codes) == expected
    assert clock.calls == 1 and codes.calls == visited


def test_totp_does_not_extend_the_window_or_reuse_a_step() -> None:
    codes = Codes({1740, 1860})
    assert matching_totp_step("123456", 58, clock=Clock(), totp=codes) is None
    assert codes.calls == [1770, 1800, 1830]


def test_totp_port_failure_propagates_without_falling_through() -> None:
    class BrokenCodes:
        def at(self, for_time: int) -> str:
            raise ValueError("synthetic code-provider failure")

    with pytest.raises(ValueError, match="synthetic code-provider failure"):
        matching_totp_step("123456", 58, clock=Clock(), totp=BrokenCodes())


def test_recovery_code_consumption_is_user_bound_case_insensitive_and_nonmutating() -> None:
    hashed = digest("recovery:user:abcdef")
    original = [hashed, "unrelated", hashed]
    assert consume_recovery_code("user", "ABCDEF", original) == ["unrelated"]
    assert original == [hashed, "unrelated", hashed]
    assert consume_recovery_code("other-user", "abcdef", original) is None
    assert consume_recovery_code("user", "unknown", original) is None
    assert consume_recovery_code("user", "abcdef", [hashed]) == []


@pytest.mark.parametrize(
    "purpose, lifetime", [("verify", 86400), ("activate", 86400), ("reset", 900), ("unknown", 900)]
)
def test_action_lifetime_retains_original_unknown_purpose_fallback(
    purpose: str, lifetime: int
) -> None:
    clock = Clock()
    assert action_expiry(purpose, clock=clock) == 1800 + lifetime
    assert clock.calls == 1


@pytest.mark.parametrize(
    "used_at, expired, unavailable, calls",
    [
        (None, False, False, 1),
        (None, True, True, 1),
        (0.0, False, False, 1),
        (1.0, False, True, 0),
        (-1.0, False, True, 0),
    ],
)
def test_action_use_truthiness_and_expiry_are_not_silently_hardened(
    used_at: float | None,
    expired: bool,
    unavailable: bool,
    calls: int,
) -> None:
    clock = Clock()
    assert (
        action_unavailable("verify", "verify", used_at, 1800 if expired else 1801, clock=clock)
        is unavailable
    )
    assert clock.calls == calls


def test_wrong_purpose_short_circuits_clock() -> None:
    clock = Clock()
    assert action_unavailable("verify", "reset", None, 1801, clock=clock)
    assert clock.calls == 0


@pytest.mark.parametrize(
    "mail, message",
    [
        (
            Mail(public_url="http://example.test", smtp_host=None),
            "An HTTPS OPENSCOPE_PUBLIC_URL is required for identity email",
        ),
        (
            Mail(public_url="https://user:password@example.test"),
            "An HTTPS OPENSCOPE_PUBLIC_URL is required for identity email",
        ),
        (Mail(smtp_host=None), "Identity email delivery is not configured"),
        (Mail(mail_from=None), "Identity email delivery is not configured"),
    ],
)
def test_mail_checks_url_before_delivery_configuration(mail: Mail, message: str) -> None:
    with pytest.raises(IdentityConfigurationError) as caught:
        require_mail_configuration(mail)
    assert str(caught.value) == message


def test_malformed_url_parser_failure_is_not_reclassified() -> None:
    with pytest.raises(ValueError, match="Invalid IPv6 URL") as caught:
        require_mail_configuration(Mail(public_url="https://["))
    assert not isinstance(caught.value, IdentityConfigurationError)


@pytest.mark.parametrize(
    "purpose, subject",
    [
        ("verify", "Verify your OpenScope email"),
        ("activate", "Activate your OpenScope workspace account"),
        ("reset", "Reset your OpenScope password"),
    ],
)
def test_action_message_keeps_fragment_token_and_exact_plaintext(
    purpose: str, subject: str
) -> None:
    require_mail_configuration(Mail())
    mail = action_mail("https://identity.example.test///", purpose, "synthetic-token")
    assert mail == ActionMail(
        subject,
        f"{subject}\n\nhttps://identity.example.test/recover"
        f"#action={purpose}&token=synthetic-token\n\nThis single-use link expires. "
        "If you did not request this action, ignore this message. Never share the link.",
    )


def test_unknown_mail_purpose_remains_a_key_error() -> None:
    with pytest.raises(KeyError, match="unknown"):
        action_mail("https://identity.example.test", "unknown", "synthetic-token")


def test_policy_values_are_immutable() -> None:
    window = rate_window("synthetic", now=1800)
    mail = action_mail("https://identity.example.test", "verify", "synthetic-token")
    with pytest.raises(FrozenInstanceError):
        window.key = "changed"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        mail.body = "changed"  # type: ignore[misc]
