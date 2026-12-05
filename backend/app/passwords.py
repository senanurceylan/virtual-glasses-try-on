"""Parola özetleme: Python standart kütüphanesindeki scrypt (bellek-yoğun KDF, RFC 7914).

Ek bağımlılık gerektirmez. Biçim:  scrypt$N$r$p$<tuz base64>$<özet base64>
Parametreler özetle birlikte saklandığı için ileride N artırılsa da eski özetler doğrulanabilir.
Varsayılanlar OWASP Password Storage Cheat Sheet'teki scrypt önerisidir (N=2^17, r=8, p=1).
"""

import base64
import hashlib
import hmac
import secrets

SCRYPT_N = 2**17
SCRYPT_R = 8
SCRYPT_P = 1
DKLEN = 32
SALT_BYTES = 16


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=DKLEN, maxmem=256 * 1024 * 1024)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    digest = _derive(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, digest = stored.split("$")
        if algo != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = _derive(password, base64.b64decode(salt), int(n), int(r), int(p))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Kullanıcı bulunamadığında da aynı sürede yanıt vermek için kullanılan sahte özet (e-posta tahminini zorlaştırır).
_DUMMY_HASH: str | None = None


def dummy_verify(password: str) -> None:
    global _DUMMY_HASH
    if _DUMMY_HASH is None or int(_DUMMY_HASH.split("$")[1]) != SCRYPT_N:
        _DUMMY_HASH = hash_password(secrets.token_hex(8))
    verify_password(password, _DUMMY_HASH)
