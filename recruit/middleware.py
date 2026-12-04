"""Resolve authentication outcomes before CSRF checks on protected routes."""
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin


class AuthenticationBoundaryMiddleware(MiddlewareMixin):
    # These are explicit public route names, not a text-based inference of intent.
    public_routes = frozenset({
        'home', 'login', 'register', 'api-csrf', 'api-login', 'api-register', 'health',
    })

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if match is None or match.url_name in self.public_routes or request.user.is_authenticated:
            return None
        if (match.url_name or '').startswith('api-'):
            return JsonResponse({'error': 'Authentication required'}, status=401)
        return redirect('login')


from django.conf import settings as _settings
from django.contrib.sessions.middleware import SessionMiddleware as _DjangoSessionMiddleware


class SafeSessionMiddleware(_DjangoSessionMiddleware):
    """Treat a session cookie the database cannot store (e.g. one containing NUL) as absent."""

    def process_request(self, request):
        key = request.COOKIES.get(_settings.SESSION_COOKIE_NAME)
        if key is not None and (not key.isprintable() or not key.isascii()):
            request.COOKIES.pop(_settings.SESSION_COOKIE_NAME, None)
        super().process_request(request)
