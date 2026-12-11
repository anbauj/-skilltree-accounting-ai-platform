import base64
import hashlib
import hmac
import json
import os
from typing import Dict, Optional

# Derive a deterministic 32-byte key from secret key env var (or default dev secret)
_RAW_SECRET = os.getenv("VAULT_SECRET_KEY", "accounting-ai-platform-vault-master-key-2026")
_KEY = hashlib.sha256(_RAW_SECRET.encode("utf-8")).digest()
_BIN_HEADER = b"ENC_PDF_V1:"


def _xor_stream(data: bytes, nonce: bytes) -> bytes:
    """Counter-mode SHA-256 stream cipher with HMAC-SHA256 authentication (zero external C deps)."""
    out = bytearray(len(data))
    block_count = (len(data) + 31) // 32
    for counter in range(block_count):
        counter_bytes = counter.to_bytes(4, "big")
        keystream = hmac.new(_KEY, nonce + counter_bytes, hashlib.sha256).digest()
        start = counter * 32
        end = min(start + 32, len(data))
        for i in range(start, end):
            out[i] = data[i] ^ keystream[i - start]
    return bytes(out)


class PIIVault:
    """
    Authenticated encryption (Encrypt-then-MAC) for sensitive taxpayer identifiers (SSN, EIN, PAN, Bank Accounts)
    and binary vault PDF files at rest.
    """

    @staticmethod
    def encrypt(plaintext: Optional[str]) -> Optional[str]:
        if plaintext is None:
            return None
        raw = plaintext.encode("utf-8")
        nonce = os.urandom(16)
        ciphertext = _xor_stream(raw, nonce)
        mac = hmac.new(_KEY, nonce + ciphertext, hashlib.sha256).digest()
        payload = base64.urlsafe_b64encode(nonce + mac + ciphertext).decode("ascii")
        return f"enc:v1:{payload}"

    @staticmethod
    def decrypt(token: Optional[str]) -> Optional[str]:
        if token is None:
            return None
        if not token.startswith("enc:v1:"):
            return token
        raw_b64 = token[len("enc:v1:"):]
        blob = base64.urlsafe_b64decode(raw_b64.encode("ascii"))
        nonce = blob[:16]
        mac = blob[16:48]
        ciphertext = blob[48:]
        expected_mac = hmac.new(_KEY, nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected_mac):
            raise ValueError("Vault integrity check failed: tampered ciphertext")
        plaintext = _xor_stream(ciphertext, nonce)
        return plaintext.decode("utf-8")

    @staticmethod
    def encrypt_bytes(raw_bytes: bytes) -> bytes:
        """Encrypts binary PDF / document bytes at rest using Encrypt-then-MAC."""
        if raw_bytes.startswith(_BIN_HEADER):
            return raw_bytes
        nonce = os.urandom(16)
        ciphertext = _xor_stream(raw_bytes, nonce)
        mac = hmac.new(_KEY, nonce + ciphertext, hashlib.sha256).digest()
        return _BIN_HEADER + nonce + mac + ciphertext

    @staticmethod
    def decrypt_bytes(blob: bytes) -> bytes:
        """Decrypts and verifies HMAC integrity of encrypted binary PDF bytes in memory."""
        if not blob.startswith(_BIN_HEADER):
            return blob
        body = blob[len(_BIN_HEADER):]
        nonce = body[:16]
        mac = body[16:48]
        ciphertext = body[48:]
        expected_mac = hmac.new(_KEY, nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected_mac):
            raise ValueError("Binary vault integrity check failed: tampered encrypted PDF")
        return _xor_stream(ciphertext, nonce)

    @classmethod
    def encrypt_dict(cls, data: Dict[str, str]) -> str:
        return cls.encrypt(json.dumps(data)) or ""

    @classmethod
    def decrypt_dict(cls, encrypted_str: Optional[str]) -> Dict[str, str]:
        if not encrypted_str:
            return {}
        if isinstance(encrypted_str, dict):
            return encrypted_str
        decrypted = cls.decrypt(encrypted_str)
        return json.loads(decrypted) if decrypted else {}

    @staticmethod
    def mask_display(value: Optional[str], pii_type: Optional[str] = None) -> str:
        """
        Produces a safe masked display value (e.g. ***-**-6789) for default UI rendering.
        Unmasking requires an explicit authorized reveal call that writes an audit event.
        """
        if not value:
            return ""
        clean = value.strip()
        if len(clean) == 11 and clean[3] == "-" and clean[6] == "-":
            return f"***-**-{clean[-4:]}"
        if len(clean) == 10 and clean[2] == "-":
            return f"**-***{clean[-4:]}"
        if len(clean) == 10 and clean[:5].isalpha() and clean[5:9].isdigit():
            return f"*****{clean[-5:]}"
        if len(clean) >= 8 and clean.isdigit():
            return f"****{clean[-4:]}"
        return clean
