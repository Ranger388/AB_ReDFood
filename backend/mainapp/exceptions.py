import uuid

from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ApiError(APIException):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        detail=None,
    ):
        self.code = code
        self.message = message
        self.detail_payload = detail or {}
        super().__init__(detail=message, code=code)
        self.status_code = status_code


def request_id_for(request) -> str:
    return request.headers.get("X-Request-Id") or f"req_{uuid.uuid4().hex[:12]}"


def api_exception_handler(exc, context):
    request = context.get("request")
    response = exception_handler(exc, context)
    request_id = request_id_for(request) if request else f"req_{uuid.uuid4().hex[:12]}"

    if isinstance(exc, ApiError):
        return Response(
            {
                "code": exc.code,
                "message": exc.message,
                "detail": exc.detail_payload,
                "request_id": request_id,
            },
            status=exc.status_code,
        )

    if response is None:
        return Response(
            {
                "code": "INTERNAL_ERROR",
                "message": "服务器内部错误",
                "detail": {},
                "request_id": request_id,
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code_by_status = {
        400: "VALIDATION_ERROR",
        401: "AUTH_REQUIRED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        429: "RATE_LIMITED",
    }
    code = code_by_status.get(response.status_code, "INTERNAL_ERROR")
    detail = response.data
    message = "请求失败"
    if isinstance(detail, dict):
        message = str(detail.get("detail") or detail.get("message") or message)
    elif isinstance(detail, list):
        message = "参数不合法"

    response.data = {
        "code": code,
        "message": message,
        "detail": detail,
        "request_id": request_id,
    }
    return response
