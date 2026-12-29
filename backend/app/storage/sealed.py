"""A backup's encrypted copy (DH1, ADR 0291): one file that only its password opens.

**The file:** ``MAGIC``, a random salt (16 bytes), a random nonce (12), the encrypted bytes and the
tag (16). AES-256 in GCM, whose tag covers the header too: a changed, cut or swapped byte anywhere
fails, as a wrong password does. The two cannot be told apart, and the message says both.

**The key** is scrypt of the password with the file's own salt (:math:`N = 2^{17}, r = 8, p = 1`:
about 128 MB and a third of a second a guess). ``MAGIC`` names the format and these numbers: a
change of either is a new one.

The bytes are read and written in blocks. ``opened`` gives them out before the tag is checked, so
its caller uses them only once it has ended without an error.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

MAGIC = b"ChartLab sealed backup 1\n"
SUFFIX = ".enc"
_SALT, _NONCE, _TAG = 16, 12, 16
_HEAD = len(MAGIC) + _SALT + _NONCE
_BLOCK = 1 << 20
_N, _R, _P = 1 << 17, 8, 1


class SealError(Exception):
    """A copy that could not be sealed or opened; the message says why, never the password."""


def _aead() -> tuple[Any, Any]:
    """``cryptography``'s AES-GCM, on use: a computer that blocks its library (Smart App Control)
    must still start the app."""
    try:
        from cryptography.exceptions import InvalidTag  # noqa: PLC0415
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # noqa: PLC0415
    except ImportError as exc:
        raise SealError(f"the encryption library did not load ({exc})") from exc

    def cipher(key: bytes, nonce: bytes, tag: bytes | None = None) -> Any:  # noqa: ANN401
        return Cipher(algorithms.AES256(key), modes.GCM(nonce, tag))

    return cipher, InvalidTag


def _key(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=256 * _R * _N, dklen=32
    )


def seal(source: Path, target: Path, password: str) -> None:
    """Write ``source`` encrypted to ``target``."""
    cipher, _ = _aead()
    salt, nonce = os.urandom(_SALT), os.urandom(_NONCE)
    head = MAGIC + salt + nonce
    lock = cipher(_key(password, salt), nonce).encryptor()
    lock.authenticate_additional_data(head)
    with source.open("rb") as src, target.open("wb") as dst:
        dst.write(head)
        while block := src.read(_BLOCK):
            dst.write(lock.update(block))
        dst.write(lock.finalize())
        dst.write(lock.tag)
        dst.flush()
        os.fsync(dst.fileno())


def opened(path: Path, password: str) -> Iterator[bytes]:
    """The bytes ``path`` was sealed from, in blocks; ``SealError`` at the end when they are not to
    be trusted (module docstring)."""
    cipher, invalid = _aead()
    left = path.stat().st_size - _HEAD - _TAG
    with path.open("rb") as src:
        head = src.read(_HEAD)
        if left < 0 or not head.startswith(MAGIC):
            raise SealError(f"{path.name} is not a ChartLab encrypted backup, or it is cut short")
        salt, nonce = head[len(MAGIC) : -_NONCE], head[-_NONCE:]
        src.seek(-_TAG, os.SEEK_END)
        tag = src.read(_TAG)
        src.seek(_HEAD)
        key = cipher(_key(password, salt), nonce, tag).decryptor()
        key.authenticate_additional_data(head)
        while left > 0 and (block := src.read(min(_BLOCK, left))):
            left -= len(block)
            yield key.update(block)
        try:
            yield key.finalize()
        except invalid as exc:
            raise SealError(
                f"{path.name} did not open: the password is not its own, or the file was changed"
            ) from exc


def verify(sealed: Path, source: Path, password: str) -> None:
    """``SealError`` unless ``sealed`` opens to the very bytes of ``source``."""
    mine = hashlib.sha256()
    for block in opened(sealed, password):
        mine.update(block)
    with source.open("rb") as src:
        if hashlib.file_digest(src, "sha256").digest() != mine.digest():
            raise SealError(f"{sealed.name} does not open to {source.name}")
