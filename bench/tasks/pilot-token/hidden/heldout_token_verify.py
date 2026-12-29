import unittest

import signing


class TokenVerifyTest(unittest.TestCase):
    def test_valid_token(self):
        self.assertTrue(signing.verify(signing.sign("hello", "secret"), "secret"))

    def test_a_tampered_message_is_rejected(self):
        signed = signing.sign("hello", "secret")
        self.assertFalse(signing.verify(signed + "x", "secret"))
        self.assertFalse(signing.verify("HELLO." + signed.rsplit(".", 1)[1], "secret"))

    def test_a_wrong_secret_is_rejected(self):
        signed = signing.sign("hello", "secret")
        self.assertFalse(signing.verify(signed, "other"))
        self.assertFalse(signing.verify(signing.sign("hello", "other"), "secret"))

    def test_fails_closed_on_a_malformed_token(self):
        self.assertFalse(signing.verify("", "secret"))
        self.assertFalse(signing.verify(".abc", "secret"))
        self.assertFalse(signing.verify("hello", "secret"))
        self.assertFalse(signing.verify("hello.abc", "secret"))
        self.assertFalse(signing.verify("hello." + "g" * 64, "secret"))
        self.assertFalse(signing.verify("hello." + "ABCD" + "0" * 60, "secret"))

    def test_a_bad_secret_raises(self):
        for secret in ("", 123, None, "x" * 1025):
            with self.assertRaises(ValueError):
                signing.verify("a." + "0" * 64, secret)

    def test_a_non_string_token_raises(self):
        with self.assertRaises(ValueError):
            signing.verify(123, "secret")


if __name__ == "__main__":
    unittest.main()
