"""La sesión del API: la misma cookie HttpOnly del sitio, sin tokens guardados en el navegador."""
from rest_framework.authentication import SessionAuthentication


class SesionDeWoof(SessionAuthentication):
    """
    La sesión de Django con dos cambios sobre la de Django REST Framework:

    - Sin sesión responde 401 y no 403: así la web distingue «inicia sesión» de «tu rol no puede».
    - Revisa el CSRF también sin sesión (login y registro), para que otra página no pueda iniciar sesión por ti.
    """

    def authenticate(self, request):
        """(usuario, None) si hay sesión; None si no la hay."""
        usuario = getattr(request._request, 'user', None)
        self.enforce_csrf(request)
        if usuario is None or not usuario.is_active:
            return None
        return usuario, None

    def authenticate_header(self, request):
        """Con esta cabecera, Django REST Framework responde 401 cuando falta la sesión."""
        return 'Session'
