"""
Peran pengguna dan pengecekan akses. Dipakai oleh SEMUA app (AGENTS.md bagian 4.5).

View fungsi:
    from accounts.peran import ADMIN, PENILAI, peran_diperlukan

    @peran_diperlukan(PENILAI)
    def form_penilaian(request): ...

View class:
    from accounts.peran import PIMPINAN, PeranDiperlukanMixin

    class RankingView(PeranDiperlukanMixin, ListView):
        peran_diperlukan = (PIMPINAN,)

Admin (dan superuser) selalu lolos, karena Admin punya akses penuh.
"""
from functools import wraps

from django.contrib.auth.mixins import AccessMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

ADMIN = "Admin"
PENILAI = "Penilai"
PIMPINAN = "Pimpinan"
SEMUA_PERAN = (ADMIN, PENILAI, PIMPINAN)


def peran_user(user):
    """Himpunan nama peran milik user. Superuser dianggap Admin."""
    if not user.is_authenticated:
        return set()
    if not hasattr(user, "_peran_cache"):
        peran = set(user.groups.values_list("name", flat=True))
        if user.is_superuser:
            peran.add(ADMIN)
        user._peran_cache = peran
    return user._peran_cache


def punya_peran(user, *peran):
    """True jika user Admin, atau punya salah satu peran yang diminta."""
    milik = peran_user(user)
    return ADMIN in milik or bool(milik.intersection(peran))


def peran_diperlukan(*peran):
    """Decorator view fungsi. Belum login: ke halaman login. Peran tidak cocok: 403."""
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not punya_peran(request.user, *peran):
                raise PermissionDenied("Peran Anda tidak memiliki akses ke halaman ini.")
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


class PeranDiperlukanMixin(AccessMixin):
    """Mixin view class. Isi atribut peran_diperlukan dengan tuple nama peran."""

    peran_diperlukan = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not punya_peran(request.user, *self.peran_diperlukan):
            raise PermissionDenied("Peran Anda tidak memiliki akses ke halaman ini.")
        return super().dispatch(request, *args, **kwargs)
