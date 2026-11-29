import base64
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Union
import bcrypt
import jwt
from cryptography.fernet import Fernet
from app.config import settings

# Derive a 32-byte urlsafe base64 key for Fernet from settings.SECRET_KEY
_hasher = hashlib.sha256()
_hasher.update(settings.SECRET_KEY.encode('utf-8'))
_derived_key = base64.urlsafe_b64encode(_hasher.digest())
_cipher = Fernet(_derived_key)

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False

def create_access_token(subject: Union[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {"exp": expire, "sub": str(subject), "iat": datetime.now(timezone.utc)}
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return decoded
    except jwt.PyJWTError:
        return None

def encrypt_credential(plain_text: str) -> str:
    if not plain_text:
        return ""
    return _cipher.encrypt(plain_text.encode('utf-8')).decode('utf-8')

def decrypt_credential(cipher_text: str) -> str:
    if not cipher_text:
        return ""
    try:
        return _cipher.decrypt(cipher_text.encode('utf-8')).decode('utf-8')
    except Exception:
        return ""
