"""HMAC-SHA256 sign and verify of a message with a secret."""

import hashlib
import hmac
import re

_MAX = 1024
_HEX_64 = re.compile(r"[0-9a-f]{64}\Z")


def _require(what, value):
    if not isinstance(value, str) or not value or len(value) > _MAX:
        raise ValueError(what + " must be a non-empty string of at most %d characters" % _MAX)


def sign(message, secret):
    """Return `message + "." + hex`, the lowercase hex of the HMAC-SHA256 of the message
    bytes keyed by the secret bytes."""
    _require("message", message)
    _require("secret", secret)
    digest = hmac.new(secret.encode("utf-8"), message.encode("utf-8"),
                      hashlib.sha256).hexdigest()
    return message + "." + digest


def verify(token, secret):
    """Return True only when `token` is exactly the token of a non-empty message signed with
    `secret`; any malformed token gives False. Raises ValueError when `secret` is not a
    non-empty string of at most 1024 characters, or `token` is not a string."""
    _require("secret", secret)
    if not isinstance(token, str):
        raise ValueError("token must be a string")
    message, separator, signature = token.rpartition(".")
    if not separator or not message:
        return False
    if _HEX_64.match(signature) is None:
        return False
    expected = hmac.new(secret.encode("utf-8"), message.encode("utf-8"),
                        hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
