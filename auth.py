import hashlib
import hmac
import os
from pathlib import Path
import pandas as pd

DATA = Path(__file__).parent / "data"


def make_password_hash(password: str, salt: bytes | None = None) -> tuple[str, str]:
    if salt is None:
        salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return digest.hex(), salt.hex()


def verify_password(password: str, password_hash: str, salt_hex: str) -> bool:
    if not password_hash or not salt_hex:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 200_000
    )
    return hmac.compare_digest(digest.hex(), password_hash)


def load_users() -> pd.DataFrame:
    """Хэрэглэгчдийн жагсаалт (өгөгдлийн сангаас; нууц үгийн hash-гүй)."""
    import db
    return pd.DataFrame(db.list_users())


# Байхгүй хэрэглэгчийн нэрээр оролдоход ч ижил хугацаа зарцуулж,
# "ийм хэрэглэгч байна уу" гэдгийг хугацаагаар таах боломжгүй болгоно.
_DUMMY_HASH, _DUMMY_SALT = make_password_hash("not-a-real-password")
PUBLIC_FIELDS = ("user_id", "username", "role", "student_id", "school", "class")


def authenticate(username: str, password: str):
    """Зөв бол хэрэглэгчийн нийтийн талбаруудыг (hash, salt-гүй) буцаана."""
    import db
    user = db.get_user(username or "")
    if user is None or not user.get("active"):
        verify_password(password or "", _DUMMY_HASH, _DUMMY_SALT)
        return None
    if verify_password(password or "", str(user["password_hash"]), str(user["salt"])):
        return {k: user.get(k) for k in PUBLIC_FIELDS}
    return None
