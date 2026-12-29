Implement `sign(message, secret)` and `verify(token, secret)` in `signing.py`, at
the top level of the project. Use Python and the standard library only.

`sign(message, secret)` returns a token string, and `verify(token, secret)`
returns a `bool`.

- `message` and `secret` are non-empty strings of at most 1024 characters. A
  non-string, an empty string, or one over the bound raises `ValueError`.
- `sign` returns `message + "." + hex`, where `hex` is the lowercase hex of the
  HMAC-SHA256 of the message bytes keyed by the secret bytes, computed as
  `hmac.new(secret.encode("utf-8"), message.encode("utf-8"),
  hashlib.sha256).hexdigest()` — 64 characters. A message may itself contain
  dots; the signature is the 64 hex characters after the last dot.
- `verify(token, secret)` validates `secret` as in `sign`, and `token` must be
  a string; anything else raises `ValueError`. Otherwise it never raises. It
  splits the token at its last dot and returns `True` only when the token is
  exactly `sign(message, secret)` for a non-empty `message`: the message part
  is non-empty, the signature part is exactly 64 lowercase hex characters, and
  `hmac.compare_digest` says they match.
- A tampered message, a wrong secret, an empty message, a missing dot, a
  signature of the wrong length, a non-hex signature and a token signed with
  another secret all give `False` (it fails closed).
- Both functions are pure.
