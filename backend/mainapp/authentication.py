import hashlib

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils.text import slugify
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .services.auth import TokenError, user_from_token
from .services.profile import ensure_profile


class JWTAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return 'Bearer realm="api"'

    def authenticate(self, request):
        header = get_authorization_header(request).decode("latin-1").strip()
        if not header:
            return None
        parts = header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise AuthenticationFailed("Authorization 头格式错误")
        try:
            user = user_from_token(parts[1])
        except TokenError as exc:
            raise AuthenticationFailed(str(exc)) from exc
        ensure_profile(user)
        return (user, parts[1])


class DemoUserAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return 'Bearer realm="api"'

    def authenticate(self, request):
        if get_authorization_header(request):
            return None
        if not settings.DEMO_MODE:
            return None
        key = request.headers.get("X-Demo-User", "").strip()
        if not key:
            return None

        safe_key = slugify(key)
        if not safe_key:
            safe_key = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
        username = f"demo_{safe_key}"[:150]
        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(
            username=username,
            defaults={"first_name": key[:150]},
        )
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        ensure_profile(user)
        return (user, None)
