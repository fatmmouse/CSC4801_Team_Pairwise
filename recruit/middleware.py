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
