"""Symmetric encryption for academic-system credentials at rest.

The Fernet key is derived deterministically from the deployment's
``JWT_SECRET_KEY`` so encrypted rows survive service restarts without writing
an extra secret to disk. Rotating the JWT secret invalidates stored credentials
(the user simply re-binds), which is the desired fail-closed behaviour.
"""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from common.config import get_settings

_CONTEXT = b"jw-account-credential-v1"


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    secret = get_settings().jwt_secret_key.encode("utf-8")
    digest = hashlib.sha256(_CONTEXT + b"\x00" + secret).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str) -> str:
    """Encrypt a plaintext credential into a URL-safe token."""

    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(token: str) -> str:
    """Decrypt a stored credential. Raises ValueError on tampered/rotated keys."""

    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("凭证已失效，请重新绑定教务系统账号。") from exc


def mask(value: str) -> str:
    """Mask a student number for display, e.g. 2024001234 -> 2024****1234."""

    text = str(value or "")
    if len(text) <= 4:
        return "*" * len(text)
    if len(text) <= 8:
        return text[:2] + "*" * (len(text) - 4) + text[-2:]
    return text[:4] + "*" * (len(text) - 8) + text[-4:]
