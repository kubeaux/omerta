from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.urls import Resolver404, resolve


class LoginRequiredMiddleware:
    """Connexion obligatoire par défaut : une nouvelle vue est privée sans rien faire.

    Sont publiques : les noms d'URL de settings.PUBLIC_URL_NAMES et les chemins
    commençant par settings.PUBLIC_PATH_PREFIXES (admin, static).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated or request.path.startswith(settings.PUBLIC_PATH_PREFIXES):
            return self.get_response(request)
        try:
            match = resolve(request.path_info)
        except Resolver404:
            return self.get_response(request)  # laisse Django répondre 404
        if match.url_name in settings.PUBLIC_URL_NAMES:
            return self.get_response(request)
        return redirect_to_login(request.get_full_path())
