import mldsa
import pytest
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey


def test_a_signature_holds_only_for_its_manifest_and_key():
    key = MLDSA65PrivateKey.generate()
    public = mldsa.load_public(mldsa.public_text(key.public_key()))
    sig = mldsa.sign(key, b'{"release": "2026.12.0"}')
    assert mldsa.verify(public, b'{"release": "2026.12.0"}', sig)
    assert not mldsa.verify(public, b'{"release": "2026.12.1"}', sig)
    assert not mldsa.verify(mldsa.load_public(mldsa.public_text(MLDSA65PrivateKey.generate().public_key())),
                            b'{"release": "2026.12.0"}', sig)
    assert not mldsa.verify(public, b"x", "not base64!")


def test_the_context_is_part_of_the_signature():
    key = MLDSA65PrivateKey.generate()
    import base64

    other = base64.b64encode(key.sign(b"m", b"other context")).decode()
    assert not mldsa.verify(key.public_key(), b"m", other)


def test_keygen_sign_verify_with_the_command_line(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MLDSA_SIGNING_PASSWORD", "a long test password")
    secret, public, manifest = tmp_path / "mldsa.key", tmp_path / "mldsa.pub", tmp_path / "manifest.json"
    manifest.write_bytes(b'{"format": 1}')
    assert mldsa.main(["keygen", str(secret), str(public)]) == 0
    assert b"ENCRYPTED PRIVATE KEY" in secret.read_bytes() and len(public.read_text().strip()) == 2604
    assert mldsa.main(["sign", str(secret), str(manifest)]) == 0
    assert mldsa.main(["verify", str(public), str(manifest)]) == 0
    manifest.write_bytes(b'{"format": 2}')
    assert mldsa.main(["verify", str(public), str(manifest)]) == 1
    with pytest.raises(SystemExit):
        mldsa.main(["keygen", str(secret), str(public)])  # never overwrites a secret key
