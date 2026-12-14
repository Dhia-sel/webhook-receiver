import pytest

from common.signature import compute_signature, verify_signature

SECRET = "test-secret"
BODY = '{"event_id":"evt_1","type":"order.created"}'
NOW = 1_800_000_000


def sign(ts=NOW, body=BODY, secret=SECRET):
    return compute_signature(secret, str(ts), body)


def test_valid_signature_is_accepted():
    assert verify_signature(SECRET, str(NOW), BODY, sign(), now=NOW) is True


def test_wrong_secret_is_rejected():
    sig = sign(secret="autre-secret")
    assert verify_signature(SECRET, str(NOW), BODY, sig, now=NOW) is False


def test_modified_body_is_rejected():
    sig = sign()
    assert verify_signature(SECRET, str(NOW), BODY + " ", sig, now=NOW) is False


def test_modified_timestamp_is_rejected():
    sig = sign()
    assert verify_signature(SECRET, str(NOW + 1), BODY, sig, now=NOW) is False


def test_expired_timestamp_is_rejected():
    ts = NOW - 301
    assert verify_signature(SECRET, str(ts), BODY, sign(ts=ts), now=NOW) is False


def test_future_timestamp_is_rejected():
    ts = NOW + 301
    assert verify_signature(SECRET, str(ts), BODY, sign(ts=ts), now=NOW) is False


def test_timestamp_at_tolerance_limit_is_accepted():
    ts = NOW - 300
    assert verify_signature(SECRET, str(ts), BODY, sign(ts=ts), now=NOW) is True


def test_non_numeric_timestamp_is_rejected():
    assert verify_signature(SECRET, "abc", BODY, sign(), now=NOW) is False


@pytest.mark.parametrize(
    "secret, timestamp, signature",
    [
        ("", str(NOW), "abc"),
        (SECRET, "", "abc"),
        (SECRET, str(NOW), ""),
    ],
)
def test_missing_values_are_rejected(secret, timestamp, signature):
    assert verify_signature(secret, timestamp, BODY, signature, now=NOW) is False


def test_non_ascii_signature_does_not_crash():
    assert verify_signature(SECRET, str(NOW), BODY, "é" * 64, now=NOW) is False