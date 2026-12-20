"""Pure-stdlib AES-256-GCM + PBKDF2-HMAC-SHA256 encryption compatible with Web Crypto API."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import struct

ENVELOPE_VERSION: int = 1
FLAG_DEFLATE: int = 0x01
SALT_LENGTH: int = 16
IV_LENGTH: int = 12
TAG_LENGTH: int = 16
PBKDF2_ITERATIONS: int = 150_000
AES_KEY_LENGTH: int = 32

# Standard AES (Rijndael) S-box
_SBOX: tuple[int, ...] = (
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
)

_RCON: tuple[int, ...] = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40)

# Precomputed GF(2^8) multiplication tables for MixColumns (x2 and x3)
_MUL2: tuple[int, ...] = tuple(((b << 1) ^ (0x1B if (b & 0x80) else 0)) & 0xFF for b in range(256))
_MUL3: tuple[int, ...] = tuple(_MUL2[b] ^ b for b in range(256))

_GHASH_R: int = 0xE1000000000000000000000000000000


class DecryptionError(ValueError):
    """Raised when AES-256-GCM authentication fails (wrong password or tampered data)."""


def _expand_key_256(key: bytes) -> list[bytes]:
    """Expand a 32-byte AES-256 key into 15 round keys (16 bytes each)."""
    if len(key) != AES_KEY_LENGTH:
        raise ValueError(f"AES-256 requires a 32-byte key, got {len(key)} bytes.")

    words: list[list[int]] = [list(key[i : i + 4]) for i in range(0, 32, 4)]
    for i in range(8, 60):
        temp = words[i - 1].copy()
        if i % 8 == 0:
            temp = [
                _SBOX[temp[1]] ^ _RCON[(i // 8) - 1],
                _SBOX[temp[2]],
                _SBOX[temp[3]],
                _SBOX[temp[0]],
            ]
        elif i % 8 == 4:
            temp = [_SBOX[b] for b in temp]
        prev = words[i - 8]
        words.append([prev[j] ^ temp[j] for j in range(4)])

    round_keys: list[bytes] = []
    for r in range(15):
        block = bytearray()
        for w in words[r * 4 : (r + 1) * 4]:
            block.extend(w)
        round_keys.append(bytes(block))
    return round_keys


def _aes256_encrypt_block(block: bytes, round_keys: list[bytes]) -> bytes:
    """Encrypt a single 16-byte block using pre-expanded AES-256 round keys."""
    sbox = _SBOX
    mul2 = _MUL2
    mul3 = _MUL3

    rk0 = round_keys[0]
    s0 = block[0] ^ rk0[0]
    s1 = block[1] ^ rk0[1]
    s2 = block[2] ^ rk0[2]
    s3 = block[3] ^ rk0[3]
    s4 = block[4] ^ rk0[4]
    s5 = block[5] ^ rk0[5]
    s6 = block[6] ^ rk0[6]
    s7 = block[7] ^ rk0[7]
    s8 = block[8] ^ rk0[8]
    s9 = block[9] ^ rk0[9]
    s10 = block[10] ^ rk0[10]
    s11 = block[11] ^ rk0[11]
    s12 = block[12] ^ rk0[12]
    s13 = block[13] ^ rk0[13]
    s14 = block[14] ^ rk0[14]
    s15 = block[15] ^ rk0[15]

    for r in range(1, 14):
        # SubBytes + ShiftRows
        t0, t1, t2, t3 = sbox[s0], sbox[s5], sbox[s10], sbox[s15]
        t4, t5, t6, t7 = sbox[s4], sbox[s9], sbox[s14], sbox[s3]
        t8, t9, t10, t11 = sbox[s8], sbox[s13], sbox[s2], sbox[s7]
        t12, t13, t14, t15 = sbox[s12], sbox[s1], sbox[s6], sbox[s11]

        # MixColumns + AddRoundKey
        rk = round_keys[r]
        s0 = mul2[t0] ^ mul3[t1] ^ t2 ^ t3 ^ rk[0]
        s1 = t0 ^ mul2[t1] ^ mul3[t2] ^ t3 ^ rk[1]
        s2 = t0 ^ t1 ^ mul2[t2] ^ mul3[t3] ^ rk[2]
        s3 = mul3[t0] ^ t1 ^ t2 ^ mul2[t3] ^ rk[3]

        s4 = mul2[t4] ^ mul3[t5] ^ t6 ^ t7 ^ rk[4]
        s5 = t4 ^ mul2[t5] ^ mul3[t6] ^ t7 ^ rk[5]
        s6 = t4 ^ t5 ^ mul2[t6] ^ mul3[t7] ^ rk[6]
        s7 = mul3[t4] ^ t5 ^ t6 ^ mul2[t7] ^ rk[7]

        s8 = mul2[t8] ^ mul3[t9] ^ t10 ^ t11 ^ rk[8]
        s9 = t8 ^ mul2[t9] ^ mul3[t10] ^ t11 ^ rk[9]
        s10 = t8 ^ t9 ^ mul2[t10] ^ mul3[t11] ^ rk[10]
        s11 = mul3[t8] ^ t9 ^ t10 ^ mul2[t11] ^ rk[11]

        s12 = mul2[t12] ^ mul3[t13] ^ t14 ^ t15 ^ rk[12]
        s13 = t12 ^ mul2[t13] ^ mul3[t14] ^ t15 ^ rk[13]
        s14 = t12 ^ t13 ^ mul2[t14] ^ mul3[t15] ^ rk[14]
        s15 = mul3[t12] ^ t13 ^ t14 ^ mul2[t15] ^ rk[15]

    # Final round (SubBytes + ShiftRows + AddRoundKey, no MixColumns)
    rk14 = round_keys[14]
    return bytes(
        (
            sbox[s0] ^ rk14[0],
            sbox[s5] ^ rk14[1],
            sbox[s10] ^ rk14[2],
            sbox[s15] ^ rk14[3],
            sbox[s4] ^ rk14[4],
            sbox[s9] ^ rk14[5],
            sbox[s14] ^ rk14[6],
            sbox[s3] ^ rk14[7],
            sbox[s8] ^ rk14[8],
            sbox[s13] ^ rk14[9],
            sbox[s2] ^ rk14[10],
            sbox[s7] ^ rk14[11],
            sbox[s12] ^ rk14[12],
            sbox[s1] ^ rk14[13],
            sbox[s6] ^ rk14[14],
            sbox[s11] ^ rk14[15],
        )
    )


def _gf_mul(x: int, y: int) -> int:
    """Multiply two 128-bit elements in GF(2^128) per NIST SP 800-38D."""
    z = 0
    v = y
    for i in range(127, -1, -1):
        if (x >> i) & 1:
            z ^= v
        if v & 1:
            v = (v >> 1) ^ _GHASH_R
        else:
            v >>= 1
    return z


def _ghash(h_int: int, aad: bytes, ciphertext: bytes) -> int:
    """Compute GHASH(H, AAD, C) as a 128-bit integer."""
    y = 0
    for data in (aad, ciphertext):
        full_blocks = (len(data) // 16) * 16
        for offset in range(0, full_blocks, 16):
            blk = int.from_bytes(data[offset : offset + 16], "big")
            y = _gf_mul(y ^ blk, h_int)
        rem = len(data) - full_blocks
        if rem:
            padded = data[full_blocks:] + bytes(16 - rem)
            y = _gf_mul(y ^ int.from_bytes(padded, "big"), h_int)

    len_block = struct.pack(">QQ", len(aad) * 8, len(ciphertext) * 8)
    y = _gf_mul(y ^ int.from_bytes(len_block, "big"), h_int)
    return y


def _gctr(round_keys: list[bytes], icb: bytes, data: bytes) -> bytes:
    """Run AES-256 GCTR mode starting from 16-byte initial counter block `icb`."""
    if not data:
        return b""

    prefix = icb[:12]
    counter = struct.unpack(">I", icb[12:])[0]
    out = bytearray(len(data))

    for offset in range(0, len(data), 16):
        cb = prefix + struct.pack(">I", counter)
        keystream = _aes256_encrypt_block(cb, round_keys)
        chunk = data[offset : offset + 16]
        for j, byte in enumerate(chunk):
            out[offset + j] = byte ^ keystream[j]
        counter = (counter + 1) & 0xFFFFFFFF

    return bytes(out)


def _compute_j0(h_int: int, iv: bytes) -> bytes:
    """Compute initial counter block J0 per NIST SP 800-38D Section 7.1."""
    if len(iv) == 12:
        return iv + b"\x00\x00\x00\x01"
    s = (16 - (len(iv) % 16)) % 16
    padded = iv + bytes(s + 8) + struct.pack(">Q", len(iv) * 8)
    y = 0
    for offset in range(0, len(padded), 16):
        y = _gf_mul(y ^ int.from_bytes(padded[offset : offset + 16], "big"), h_int)
    return y.to_bytes(16, "big")


def aes256_gcm_encrypt(
    key: bytes, iv: bytes, plaintext: bytes, aad: bytes = b""
) -> tuple[bytes, bytes]:
    """Encrypt plaintext with AES-256-GCM and return (ciphertext, 16-byte tag)."""
    round_keys = _expand_key_256(key)
    h_int = int.from_bytes(_aes256_encrypt_block(bytes(16), round_keys), "big")
    j0 = _compute_j0(h_int, iv)
    inc_j0 = j0[:12] + struct.pack(">I", (struct.unpack(">I", j0[12:])[0] + 1) & 0xFFFFFFFF)

    ciphertext = _gctr(round_keys, inc_j0, plaintext)
    s_int = _ghash(h_int, aad, ciphertext)
    tag = (s_int ^ int.from_bytes(_aes256_encrypt_block(j0, round_keys), "big")).to_bytes(
        16, "big"
    )
    return ciphertext, tag


def aes256_gcm_decrypt(
    key: bytes, iv: bytes, ciphertext: bytes, tag: bytes, aad: bytes = b""
) -> bytes:
    """Authenticate and decrypt AES-256-GCM ciphertext; raises DecryptionError on mismatch."""
    if len(tag) != TAG_LENGTH:
        raise DecryptionError("Invalid GCM authentication tag length.")
    round_keys = _expand_key_256(key)
    h_int = int.from_bytes(_aes256_encrypt_block(bytes(16), round_keys), "big")
    j0 = _compute_j0(h_int, iv)

    s_int = _ghash(h_int, aad, ciphertext)
    expected_tag = (
        s_int ^ int.from_bytes(_aes256_encrypt_block(j0, round_keys), "big")
    ).to_bytes(16, "big")
    if not hmac.compare_digest(expected_tag, tag):
        raise DecryptionError("Wrong password or corrupted encrypted payload.")

    inc_j0 = j0[:12] + struct.pack(">I", (struct.unpack(">I", j0[12:])[0] + 1) & 0xFFFFFFFF)
    return _gctr(round_keys, inc_j0, ciphertext)


def derive_key(password: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> bytes:
    """Derive a 256-bit AES key using PBKDF2-HMAC-SHA256 (matching Web Crypto API)."""
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations, dklen=AES_KEY_LENGTH
    )


def encrypt_envelope(
    payload: bytes, password: str, *, compressed: bool = False
) -> bytes:
    """Pack payload into a versioned PBKDF2 + AES-256-GCM envelope.

    Layout: [1B version=1][1B flags][16B salt][12B iv][ciphertext || 16B tag]
    AAD:    first 2 header bytes (version + flags)
    """
    if not password:
        raise ValueError("Password must not be empty.")
    flags = FLAG_DEFLATE if compressed else 0
    header = bytes((ENVELOPE_VERSION, flags))
    salt = secrets.token_bytes(SALT_LENGTH)
    iv = secrets.token_bytes(IV_LENGTH)
    key = derive_key(password, salt)
    ciphertext, tag = aes256_gcm_encrypt(key, iv, payload, aad=header)
    return header + salt + iv + ciphertext + tag


def decrypt_envelope(envelope: bytes, password: str) -> tuple[bytes, bool]:
    """Authenticate and decrypt an envelope, returning (payload_bytes, is_compressed)."""
    min_len = 2 + SALT_LENGTH + IV_LENGTH + TAG_LENGTH
    if len(envelope) < min_len:
        raise DecryptionError("Encrypted envelope is truncated.")
    version = envelope[0]
    flags = envelope[1]
    if version != ENVELOPE_VERSION:
        raise DecryptionError(f"Unsupported encryption envelope version: {version}.")

    header = envelope[:2]
    salt = envelope[2 : 2 + SALT_LENGTH]
    iv = envelope[2 + SALT_LENGTH : 2 + SALT_LENGTH + IV_LENGTH]
    ct_and_tag = envelope[2 + SALT_LENGTH + IV_LENGTH :]
    ciphertext = ct_and_tag[:-TAG_LENGTH]
    tag = ct_and_tag[-TAG_LENGTH:]

    key = derive_key(password, salt)
    plaintext = aes256_gcm_decrypt(key, iv, ciphertext, tag, aad=header)
    return plaintext, bool(flags & FLAG_DEFLATE)
