import logging

from accounts.models import User


logger = logging.getLogger("club.audit")


class AdminActionAuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = getattr(request, "user", None)
        if (
            user
            and user.is_authenticated
            and (user.is_superuser or user.role in {User.Role.ADMIN, User.Role.COACH, User.Role.HEAD_COACH})
            and request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and request.path.startswith(("/api/", "/admin/"))
        ):
            logger.info(
                "Administrative request completed",
                extra={
                    "actor_id": user.id,
                    "method": request.method,
                    "path": request.path,
                    "status_code": response.status_code,
                },
            )
        return response
