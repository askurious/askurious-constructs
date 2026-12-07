"""Post-quantum signature of a release: ML-DSA-65 (FIPS 204) beside the Ed25519 signature of minisign.

Askurious takes a release only when both signatures hold, once it carries the ML-DSA key: a forgery then has to
break Ed25519 and ML-DSA. The signature covers the bytes of manifest.json with the context string CONTEXT; the file
manifest.json.mldsa holds it in base64, mldsa.pub the raw public key in base64 (one line each).

    python tools/mldsa.py keygen mldsa.key mldsa.pub        new key pair; asks for a password, the secret key only
                                                            encrypted (PKCS#8, owner-only file)
    python tools/mldsa.py sign mldsa.key dist/manifest.json  writes dist/manifest.json.mldsa (password from
                                                            MLDSA_SIGNING_PASSWORD or asked)
    python tools/mldsa.py verify mldsa.pub dist/manifest.json  checks dist/manifest.json.mldsa

Needs cryptography >= 47 (requirements.txt).
"""
from __future__ import annotations

import argparse
import base64
import getpass
import os
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey

CONTEXT = b"askurious-constructs manifest"  # the same in Askurious (app/construct_catalog.py, PQ_CONTEXT)
SUFFIX = ".mldsa"


def _password(confirm: bool = False) -> bytes:
    given = os.environ.get("MLDSA_SIGNING_PASSWORD")
    if given:
        return given.encode()
    first = getpass.getpass("Password of the ML-DSA key: ")
    if confirm and getpass.getpass("Again: ") != first:
        sys.exit("The passwords differ.")
    if len(first) < 12:
        sys.exit("At least 12 characters.")
    return first.encode()


def public_text(key: MLDSA65PublicKey) -> str:
    return base64.b64encode(key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()


def load_public(text: str) -> MLDSA65PublicKey:
    return MLDSA65PublicKey.from_public_bytes(base64.b64decode(text.strip(), validate=True))


def sign(key: MLDSA65PrivateKey, data: bytes) -> str:
    return base64.b64encode(key.sign(data, CONTEXT)).decode() + "\n"


def verify(public: MLDSA65PublicKey, data: bytes, signature: str) -> bool:
    try:
        public.verify(base64.b64decode("".join(signature.split()), validate=True), data, CONTEXT)
    except (InvalidSignature, ValueError):
        return False
    return True


def keygen(secret_path: Path, public_path: Path) -> None:
    if secret_path.exists():
        sys.exit(f"{secret_path} exists already; nothing written.")
    key = MLDSA65PrivateKey.generate()
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.BestAvailableEncryption(_password(confirm=True)))
    fd = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(pem)
    public_path.write_text(public_text(key.public_key()) + "\n", encoding="ascii")
    print(f"{secret_path} (secret, encrypted) and {public_path} written.")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("keygen")
    k.add_argument("secret", type=Path)
    k.add_argument("public", type=Path)
    s = sub.add_parser("sign")
    s.add_argument("secret", type=Path)
    s.add_argument("manifest", type=Path)
    v = sub.add_parser("verify")
    v.add_argument("public", type=Path)
    v.add_argument("manifest", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "keygen":
        keygen(a.secret, a.public)
        return 0
    if a.cmd == "sign":
        key = serialization.load_pem_private_key(a.secret.read_bytes(), _password())
        if not isinstance(key, MLDSA65PrivateKey):
            sys.exit("Not an ML-DSA-65 key.")
        Path(str(a.manifest) + SUFFIX).write_text(sign(key, a.manifest.read_bytes()), encoding="ascii")
        return 0
    ok = verify(load_public(a.public.read_text(encoding="ascii")), a.manifest.read_bytes(),
                Path(str(a.manifest) + SUFFIX).read_text(encoding="ascii"))
    print("Signature OK" if ok else "Signature does NOT hold")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
