from rest_framework.authentication import SessionAuthentication


class SessionAuthentication401(SessionAuthentication):
    """Возвращает 401 вместо 403, когда сессия отсутствует или истекла."""

    def authenticate_header(self, request):
        return "Session"
