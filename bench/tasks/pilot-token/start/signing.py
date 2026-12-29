"""HMAC-SHA256 sign and verify of a message with a secret."""


def sign(message, secret):
    """Return the signed token of `message`."""
    raise NotImplementedError


def verify(token, secret):
    """Return whether `token` is a valid token of a message under `secret`."""
    raise NotImplementedError
