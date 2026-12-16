from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.views import LoginView, LogoutView
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from .forms import GantiSandiForm, LoginForm, PenggunaTambahForm, PenggunaUbahForm, SandiForm
from .peran import ADMIN, SEMUA_PERAN, peran_diperlukan


class MasukView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class KeluarView(LogoutView):
    """Logout wajib lewat POST (tombol di form), bukan tautan biasa."""


# --- Kelola pengguna (khusus Admin) -------------------------------------------------------
def _pengguna_bisa_diubah():
    """Superuser hanya dikelola lewat admin Django, bukan dari halaman ini."""
    return get_user_model().objects.filter(is_superuser=False)


@peran_diperlukan(ADMIN)
def pengguna_daftar(request):
    q = request.GET.get("q", "").strip()
    pengguna = get_user_model().objects.prefetch_related("groups").order_by("username")
    if q:
        pengguna = pengguna.filter(Q(username__icontains=q) | Q(first_name__icontains=q))
    return render(request, "accounts/pengguna_daftar.html", {"pengguna": pengguna, "q": q})


@peran_diperlukan(ADMIN)
def pengguna_tambah(request):
    form = PenggunaTambahForm(request.POST or None, pengguna_login=request.user)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(request, f"Pengguna {user.username} berhasil ditambahkan.")
        return redirect("accounts:pengguna_daftar")
    return render(request, "accounts/pengguna_form.html", {"form": form, "judul": "Tambah pengguna"})


@peran_diperlukan(ADMIN)
def pengguna_ubah(request, pk):
    target = get_object_or_404(_pengguna_bisa_diubah(), pk=pk)
    form = PenggunaUbahForm(request.POST or None, instance=target, pengguna_login=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Data pengguna {target.username} disimpan.")
        return redirect("accounts:pengguna_daftar")
    return render(request, "accounts/pengguna_form.html", {"form": form, "judul": f"Ubah pengguna {target.username}", "target": target})


@peran_diperlukan(ADMIN)
def pengguna_sandi(request, pk):
    target = get_object_or_404(_pengguna_bisa_diubah(), pk=pk)
    form = SandiForm(target, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Kata sandi {target.username} sudah diatur ulang.")
        return redirect("accounts:pengguna_daftar")
    return render(request, "accounts/pengguna_form.html", {"form": form, "judul": f"Atur ulang kata sandi {target.username}", "target": target})


@peran_diperlukan(*SEMUA_PERAN)
def sandi_saya(request):
    """Setiap pengguna bisa mengganti kata sandinya sendiri tanpa lewat Admin."""
    form = GantiSandiForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)  # tetap login setelah ganti sandi
        messages.success(request, "Kata sandi Anda sudah diganti.")
        return redirect("dashboard")
    return render(request, "accounts/pengguna_form.html", {
        "form": form, "judul": "Ganti kata sandi", "kicker": "Akun saya", "url_batal": "dashboard",
    })
