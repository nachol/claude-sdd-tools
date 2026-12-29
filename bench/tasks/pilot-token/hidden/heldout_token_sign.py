import hashlib
import hmac
import unittest

import signing


class TokenSignTest(unittest.TestCase):
    def test_sign_format(self):
        signed = signing.sign("hello", "secret")
        message, dot, signature = signed.rpartition(".")
        self.assertEqual(dot, ".")
        self.assertEqual(message, "hello")
        self.assertEqual(len(signature), 64)
        self.assertEqual(signature, signature.lower())

    def test_signature_is_the_hmac_hex(self):
        signed = signing.sign("hello", "secret")
        expected = hmac.new(b"secret", b"hello", hashlib.sha256).hexdigest()
        self.assertEqual(signed, "hello." + expected)

    def test_a_message_may_contain_dots(self):
        signed = signing.sign("a.b.c", "secret")
        self.assertEqual(signed.rpartition(".")[0], "a.b.c")
        self.assertEqual(len(signed.rsplit(".", 1)[1]), 64)

    def test_sign_is_pure(self):
        message = "hello"
        secret = "secret"
        signing.sign(message, secret)
        self.assertEqual(message, "hello")
        self.assertEqual(secret, "secret")


if __name__ == "__main__":
    unittest.main()
