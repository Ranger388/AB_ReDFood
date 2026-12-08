import base64
import hashlib
import hmac
import json
import time
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model


class TokenError(Exception):
    pass


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode((value + padding).encode("ascii"))


def encode_token(user, token_type: str, ttl_seconds: int) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user.pk),
        "username": user.username,
        "type": token_type,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    signing_input = ".".join(
        [
            _b64encode(json.dumps(header, separators=(",", ":")).encode()),
            _b64encode(json.dumps(payload, separators=(",", ":")).encode()),
        ]
    )
    signature = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{signing_input}.{_b64encode(signature)}"


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    try:
        header_part, payload_part, signature_part = token.split(".")
    except ValueError as exc:
        raise TokenError("token 格式错误") from exc

    signing_input = f"{header_part}.{payload_part}"
    expected_signature = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    try:
        received_signature = _b64decode(signature_part)
    except Exception as exc:
        raise TokenError("token 签名格式错误") from exc
    if not hmac.compare_digest(expected_signature, received_signature):
        raise TokenError("token 签名无效")

    try:
        payload = json.loads(_b64decode(payload_part))
    except Exception as exc:
        raise TokenError("token 内容无效") from exc

    if payload.get("exp", 0) < int(time.time()):
        raise TokenError("token 已过期")
    if expected_type and payload.get("type") != expected_type:
        raise TokenError("token 类型错误")
    return payload


def issue_tokens(user) -> dict:
    access = encode_token(user, "access", settings.JWT_ACCESS_TTL_SECONDS)
    refresh = encode_token(user, "refresh", settings.JWT_REFRESH_TTL_SECONDS)
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": settings.JWT_ACCESS_TTL_SECONDS,
    }


def user_from_token(token: str) -> Any:
    payload = decode_token(token, "access")
    user_model = get_user_model()
    user = user_model.objects.filter(pk=payload.get("sub"), is_active=True).first()
    if user is None:
        raise TokenError("用户不存在")
    return user
