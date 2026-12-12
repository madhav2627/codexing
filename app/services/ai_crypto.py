"""Authenticated AES-256-GCM encryption for AI provider credentials.

Security invariants:
- The master encryption secret lives ONLY in environment / Flask config (`AI_ENCRYPTION_KEY`).
- Never fall back to SECRET_KEY or any hard-coded constant.
- Never store plaintext API keys in the database or return master keys / plaintext keys to callers.
- Uses a fresh random 96-bit nonce per encryption and binds ciphertexts to provider & version AAD.
"""
from __future__ import annotations

import base64
import binascii
import hmac
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from flask import current_app

ENCRYPTION_VERSION = "aes-256-gcm-v1"
MASKED_KEY_LABEL = "•••••••••••••••• (AES-256-GCM)"


class MasterKeyNotConfiguredError(RuntimeError):
    """Raised when AI_ENCRYPTION_KEY is missing or too weak."""


class CredentialEncryptionError(RuntimeError):
    """Raised when encrypting or decrypting an API credential fails."""


def _read_raw_master_key() -> str:
    try:
        cfg_val = current_app.config.get("AI_ENCRYPTION_KEY")
    except RuntimeError:
        cfg_val = None
    raw = (cfg_val if cfg_val is not None else os.getenv("AI_ENCRYPTION_KEY", "")).strip()
    return raw


def _derive_aes_256_key(raw_master: str) -> bytes:
    """Derive a 32-byte AES-256 key from `AI_ENCRYPTION_KEY`."""
    cleaned = (raw_master or "").strip()
    if len(cleaned) < 16:
        raise MasterKeyNotConfiguredError(
            "AI_ENCRYPTION_KEY environment variable is missing or shorter than 16 characters. "
            "Configure a strong AI_ENCRYPTION_KEY on the server before saving AI credentials."
        )

    # Support direct 32-byte base64 or 64-char hex keys cleanly, or HKDF-SHA256 for passphrases.
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            padded = cleaned + ("=" * ((4 - len(cleaned) % 4) % 4))
            decoded = decoder(padded.encode("ascii"))
            if len(decoded) == 32:
                return decoded
        except Exception:
            pass

    if len(cleaned) == 64:
        try:
            decoded_hex = bytes.fromhex(cleaned)
            if len(decoded_hex) == 32:
                return decoded_hex
        except ValueError:
            pass

    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"codexing-aptitude-ai-master-v1",
        info=ENCRYPTION_VERSION.encode("utf-8"),
    )
    return hkdf.derive(cleaned.encode("utf-8"))


def is_master_key_configured() -> tuple[bool, str | None]:
    """Check cleanly whether AI_ENCRYPTION_KEY is properly set without revealing it."""
    try:
        _derive_aes_256_key(_read_raw_master_key())
        return True, None
    except MasterKeyNotConfiguredError as exc:
        return False, str(exc)


def _aad_bytes(provider: str, version: str = ENCRYPTION_VERSION) -> bytes:
    norm_provider = (provider or "gemini").strip().lower()
    return f"codexing-ai:{version}:{norm_provider}".encode("utf-8")


def encrypt_api_key(plaintext_api_key: str, provider: str) -> tuple[str, str, str]:
    """Encrypt an API key using AES-256-GCM.

    Returns `(ciphertext_b64, nonce_iv_b64, encryption_version)`.
    """
    secret = plaintext_api_key if plaintext_api_key is not None else ""
    if not secret or not secret.strip():
        raise CredentialEncryptionError("API key cannot be blank.")

    raw_master = _read_raw_master_key()
    aes_key = _derive_aes_256_key(raw_master)

    if hmac.compare_digest(secret, raw_master):
        raise CredentialEncryptionError(
            "Provider API key must be different from the server AI_ENCRYPTION_KEY master secret."
        )

    nonce = os.urandom(12)
    aesgcm = AESGCM(aes_key)
    ciphertext = aesgcm.encrypt(nonce, secret.encode("utf-8"), _aad_bytes(provider, ENCRYPTION_VERSION))
    return (
        base64.urlsafe_b64encode(ciphertext).decode("ascii"),
        base64.urlsafe_b64encode(nonce).decode("ascii"),
        ENCRYPTION_VERSION,
    )


def decrypt_api_key(ciphertext_b64: str, nonce_iv_b64: str, provider: str, version: str = ENCRYPTION_VERSION) -> str:
    """Decrypt a stored API key in backend memory only."""
    if not ciphertext_b64 or not nonce_iv_b64:
        raise CredentialEncryptionError("No encrypted API key stored.")

    aes_key = _derive_aes_256_key(_read_raw_master_key())
    try:
        ciphertext = base64.urlsafe_b64decode(ciphertext_b64.encode("ascii"))
        nonce = base64.urlsafe_b64decode(nonce_iv_b64.encode("ascii"))
    except (binascii.Error, ValueError) as exc:
        raise CredentialEncryptionError("Stored credential encoding is malformed.") from exc

    aesgcm = AESGCM(aes_key)
    try:
        plaintext = aesgcm.decrypt(nonce, ciphertext, _aad_bytes(provider, version or ENCRYPTION_VERSION))
    except InvalidTag as exc:
        raise CredentialEncryptionError(
            "Unable to decrypt stored AI credential (master key changed or ciphertext integrity check failed)."
        ) from exc
    return plaintext.decode("utf-8")


def scrub_secrets(text: str, *secrets_to_hide: str) -> str:
    """Ensure accidental API keys or master secrets never appear in returned errors or logs."""
    cleaned = str(text or "")
    candidates = list(secrets_to_hide)
    raw_master = _read_raw_master_key()
    if raw_master:
        candidates.append(raw_master)
    for sec in candidates:
        s = (sec or "").strip()
        if len(s) >= 6 and s in cleaned:
            cleaned = cleaned.replace(s, "[REDACTED]")
    return cleaned
