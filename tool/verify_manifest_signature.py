#!/usr/bin/env python3
"""Verify manifest.signed.json against manifest.json and the trusted public keys.

Envelope (written by cdm-content-manager `src/lib/manifest-signing.ts`):
{"manifest": base64 of the LF-normalised manifest.json, "signature": base64 Ed25519 signature over those bytes,
"keyId": first 16 hex characters of SHA-256 over the public key's SPKI DER}.
Trusted keys: tool/manifest_trusted_keys.json, {"publicKeys": [PEM, ...]}. CI reads it from the base commit.
No trusted keys and no signed file passes; anything else must verify.
Usage: verify_manifest_signature.py [REPOSITORY_ROOT]
"""
import base64
import hashlib
import json
import sys
from pathlib import Path

KEYS = Path(__file__).resolve().parent / "manifest_trusted_keys.json"
SIGNED = "manifest.signed.json"


def problem(root: Path, keys_file: Path = KEYS) -> str | None:
    """Why the signature may not be accepted, or None. Unreadable input raises, which also fails the run."""
    public_keys = json.loads(keys_file.read_text(encoding="utf-8"))["publicKeys"]
    signed_path = root / SIGNED
    if not signed_path.exists():
        return f"{SIGNED} is missing but trusted keys exist" if public_keys else None
    if not public_keys:
        return f"{SIGNED} exists but no trusted public key is committed"

    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import serialization

    trusted = {}
    for pem in public_keys:
        key = serialization.load_pem_public_key(pem.encode("ascii"))
        der = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        trusted[hashlib.sha256(der).hexdigest()[:16]] = key

    envelope = json.loads(signed_path.read_text(encoding="utf-8"))
    key = trusted.get(envelope["keyId"])
    if key is None:
        return f"{SIGNED} is signed with an untrusted keyId"
    signed = base64.b64decode(envelope["manifest"], validate=True)
    try:
        # A non-Ed25519 trusted key raises TypeError here: fails closed.
        key.verify(base64.b64decode(envelope["signature"], validate=True), signed)
    except InvalidSignature:
        return f"{SIGNED} signature does not verify"
    manifest = (root / "manifest.json").read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    if signed != manifest:
        return f"{SIGNED} does not carry the current manifest.json"
    return None


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    bad = problem(root)
    if bad:
        print(f"REFUSED: {bad}")
        return 1
    print("Manifest signature check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
