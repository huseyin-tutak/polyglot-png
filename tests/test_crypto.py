"""Unit tests for pure-stdlib AES-256-GCM using official NIST SP 800-38D test vectors."""

from __future__ import annotations

import pytest

from polyglot_png.crypto import (
    DecryptionError,
    aes256_gcm_decrypt,
    aes256_gcm_encrypt,
    decrypt_envelope,
    encrypt_envelope,
)


def test_nist_sp800_38d_aes256_gcm_case_13() -> None:
    # NIST GCM Test Case 13: zero key, zero 96-bit IV, empty plaintext, empty AAD
    key = bytes.fromhex("0000000000000000000000000000000000000000000000000000000000000000")
    iv = bytes.fromhex("000000000000000000000000")
    ct, tag = aes256_gcm_encrypt(key, iv, b"", b"")
    assert ct == b""
    assert tag == bytes.fromhex("530f8afbc74536b9a963b4f1c4cb738b")
    assert aes256_gcm_decrypt(key, iv, ct, tag, b"") == b""


def test_nist_sp800_38d_aes256_gcm_case_14() -> None:
    # NIST GCM Test Case 14: zero key, zero 96-bit IV, 16-byte zero plaintext
    key = bytes.fromhex("0000000000000000000000000000000000000000000000000000000000000000")
    iv = bytes.fromhex("000000000000000000000000")
    pt = bytes.fromhex("00000000000000000000000000000000")
    ct, tag = aes256_gcm_encrypt(key, iv, pt, b"")
    assert ct == bytes.fromhex("cea7403d4d606b6e074ec5d3baf39d18")
    assert tag == bytes.fromhex("d0d1c8a799996bf0265b98b5d48ab919")
    assert aes256_gcm_decrypt(key, iv, ct, tag, b"") == pt


def test_nist_sp800_38d_aes256_gcm_case_16_with_aad() -> None:
    # NIST GCM Test Case 16: non-zero key, 96-bit IV, 60-byte plaintext, 20-byte AAD
    key = bytes.fromhex("feffe9928665731c6d6a8f9467308308feffe9928665731c6d6a8f9467308308")
    iv = bytes.fromhex("cafebabefacedbaddecaf888")
    pt = bytes.fromhex(
        "d9313225f88406e5a55909c5aff5269a"
        "86a7a9531534f7da2e4c303d8a318a72"
        "1c3c0c95956809532fcf0e2449a6b525"
        "b16aedf5aa0de657ba637b39"
    )
    aad = bytes.fromhex("feedfacedeadbeeffeedfacedeadbeefabaddad2")
    expected_ct = bytes.fromhex(
        "522dc1f099567d07f47f37a32a84427d"
        "643a8cdcbfe5c0c97598a2bd2555d1aa"
        "8cb08e48590dbb3da7b08b1056828838"
        "c5f61e6393ba7a0abcc9f662"
    )
    expected_tag = bytes.fromhex("76fc6ece0f4e1768cddf8853bb2d551b")

    ct, tag = aes256_gcm_encrypt(key, iv, pt, aad)
    assert ct == expected_ct
    assert tag == expected_tag
    assert aes256_gcm_decrypt(key, iv, ct, tag, aad) == pt


def test_envelope_roundtrip_and_tamper_detection() -> None:
    payload = "Gizli Türkçe İçerik: ğüşıöç ĞÜŞİÖÇ 🔐".encode("utf-8")
    env = encrypt_envelope(payload, "süper-parola-123", compressed=True)

    pt, is_comp = decrypt_envelope(env, "süper-parola-123")
    assert pt == payload
    assert is_comp is True

    # Wrong password must fail authentication
    with pytest.raises(DecryptionError):
        decrypt_envelope(env, "yanlış-parola")

    # Tampered header flag byte (bound via AAD) must fail authentication
    tampered_header = bytearray(env)
    tampered_header[1] ^= 0x01
    with pytest.raises(DecryptionError):
        decrypt_envelope(bytes(tampered_header), "süper-parola-123")

    # Tampered ciphertext byte must fail authentication
    tampered_ct = bytearray(env)
    tampered_ct[-20] ^= 0x80
    with pytest.raises(DecryptionError):
        decrypt_envelope(bytes(tampered_ct), "süper-parola-123")
