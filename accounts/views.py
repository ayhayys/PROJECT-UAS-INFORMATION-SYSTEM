from django.contrib.auth.views import LoginView, LogoutView

from .forms import LoginForm


class MasukView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class KeluarView(LogoutView):
    """Logout wajib lewat POST (tombol di form), bukan tautan biasa."""
