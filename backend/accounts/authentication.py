from rest_framework.exceptions import AuthenticationFailed
from rest_framework.authentication import SessionAuthentication
from rest_framework_simplejwt.authentication import JWTAuthentication


class PasswordChangeRequiredJWTAuthentication(JWTAuthentication):
    """Keep temporary-password accounts limited to the password-change API."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result and result[0].must_change_password:
            allowed_path = "/api/v1/auth/password/change/"
            is_password_change = request.path == allowed_path and request.method == "POST"
            is_session_check = request.path == "/api/v1/auth/me/" and request.method == "GET"
            if not (is_password_change or is_session_check):
                raise AuthenticationFailed("Сначала задайте новый пароль.", code="password_change_required")
        return result


class PasswordChangeRequiredSessionAuthentication(SessionAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result and result[0].must_change_password:
            is_password_change = request.path == "/api/v1/auth/password/change/" and request.method == "POST"
            is_session_check = request.path == "/api/v1/auth/me/" and request.method == "GET"
            if not (is_password_change or is_session_check):
                raise AuthenticationFailed("Сначала задайте новый пароль.", code="password_change_required")
        return result
