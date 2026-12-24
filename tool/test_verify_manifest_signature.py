import base64
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_manifest_signature import KEYS, problem

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

MANIFEST = (Path(__file__).resolve().parent.parent / "manifest.json").read_bytes().replace(b"\r\n", b"\n")


def public_pem(private):
    return private.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo).decode()


def envelope(private, manifest=MANIFEST):
    der = private.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    return {"manifest": base64.b64encode(manifest).decode(), "signature": base64.b64encode(private.sign(manifest)).decode(),
            "keyId": hashlib.sha256(der).hexdigest()[:16]}


class ManifestSignature(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        # CRLF, as a Windows working tree holds it; the signed bytes are LF.
        (self.root / "manifest.json").write_bytes(MANIFEST.replace(b"\n", b"\r\n"))
        self.key = Ed25519PrivateKey.generate()

    def check(self, keys, signed=None):
        keys_file = self.root / "keys.json"
        keys_file.write_text(json.dumps({"publicKeys": [public_pem(k) for k in keys]}))
        if signed is not None:
            (self.root / "manifest.signed.json").write_text(json.dumps(signed))
        return problem(self.root, keys_file)

    def test_unsigned_without_keys_passes(self):
        self.assertIsNone(self.check([]))

    def test_good_signature_passes_with_either_key(self):
        self.assertIsNone(self.check([Ed25519PrivateKey.generate(), self.key], envelope(self.key)))

    def test_missing_signature_refused(self):
        self.assertIn("missing", self.check([self.key]))

    def test_signed_without_keys_refused(self):
        self.assertIn("no trusted", self.check([], envelope(self.key)))

    def test_untrusted_key_refused(self):
        self.assertIn("untrusted", self.check([Ed25519PrivateKey.generate()], envelope(self.key)))

    def test_bad_signature_refused(self):
        signed = envelope(self.key)
        signed["signature"] = envelope(self.key, b"other")["signature"]
        self.assertIn("does not verify", self.check([self.key], signed))

    def test_stale_manifest_refused(self):
        self.assertIn("current manifest", self.check([self.key], envelope(self.key, MANIFEST + b"\n")))

    def test_malformed_envelope_fails(self):
        with self.assertRaises(KeyError):
            self.check([self.key], {})

    def test_committed_keys_file_is_readable(self):
        self.assertIsInstance(json.loads(KEYS.read_text(encoding="utf-8"))["publicKeys"], list)


if __name__ == "__main__":
    unittest.main()
