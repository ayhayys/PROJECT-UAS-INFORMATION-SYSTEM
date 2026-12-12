from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command
from django.http import HttpResponse
from django.test import TestCase, override_settings
from django.urls import include, path, reverse
from django.views import View

from accounts.peran import ADMIN, PENILAI, PIMPINAN, PeranDiperlukanMixin, peran_diperlukan, punya_peran

PASSWORD = "uji-sandi-123"


# --- view uji untuk decorator dan mixin -------------------------------------------------
@peran_diperlukan(PENILAI)
def view_penilai(request):
    return HttpResponse("ok")


class ViewPimpinan(PeranDiperlukanMixin, View):
    peran_diperlukan = (PIMPINAN,)

    def get(self, request):
        return HttpResponse("ok")


urlpatterns = [
    path("", include("config.urls")),
    path("uji/penilai/", view_penilai, name="uji_penilai"),
    path("uji/pimpinan/", ViewPimpinan.as_view(), name="uji_pimpinan"),
]


def buat_user(username, *peran, **extra):
    user = get_user_model().objects.create_user(username=username, password=PASSWORD, **extra)
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


class GrupPeranTest(TestCase):
    def test_migrasi_membuat_tiga_grup(self):
        self.assertEqual(set(Group.objects.values_list("name", flat=True)), {ADMIN, PENILAI, PIMPINAN})


class PunyaPeranTest(TestCase):
    def test_peran_sesuai_grup(self):
        penilai = buat_user("p", PENILAI)
        self.assertTrue(punya_peran(penilai, PENILAI))
        self.assertFalse(punya_peran(penilai, PIMPINAN))

    def test_admin_dan_superuser_selalu_lolos(self):
        self.assertTrue(punya_peran(buat_user("a", ADMIN), PIMPINAN))
        self.assertTrue(punya_peran(buat_user("s", is_superuser=True), PENILAI))


@override_settings(ROOT_URLCONF=__name__)
class DecoratorDanMixinTest(TestCase):
    def test_tamu_diarahkan_ke_login(self):
        for nama in ("uji_penilai", "uji_pimpinan"):
            url = reverse(nama)
            resp = self.client.get(url)
            self.assertRedirects(resp, f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False)

    def test_peran_tidak_cocok_ditolak_403(self):
        self.client.force_login(buat_user("pim", PIMPINAN))
        resp = self.client.get(reverse("uji_penilai"))
        self.assertEqual(resp.status_code, 403)
        self.assertContains(resp, "Akses ditolak", status_code=403)

        self.client.force_login(buat_user("pen", PENILAI))
        self.assertEqual(self.client.get(reverse("uji_pimpinan")).status_code, 403)

    def test_peran_cocok_diizinkan(self):
        self.client.force_login(buat_user("pen", PENILAI))
        self.assertEqual(self.client.get(reverse("uji_penilai")).status_code, 200)
        self.client.force_login(buat_user("pim", PIMPINAN))
        self.assertEqual(self.client.get(reverse("uji_pimpinan")).status_code, 200)

    def test_admin_diizinkan_ke_semua(self):
        self.client.force_login(buat_user("adm", ADMIN))
        self.assertEqual(self.client.get(reverse("uji_penilai")).status_code, 200)
        self.assertEqual(self.client.get(reverse("uji_pimpinan")).status_code, 200)


class LoginLogoutTest(TestCase):
    def setUp(self):
        self.user = buat_user("penilai1", PENILAI)

    def test_halaman_login_tampil(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertContains(resp, "Nama pengguna")
        self.assertContains(resp, "Kata sandi")

    def test_login_berhasil(self):
        resp = self.client.post(reverse("accounts:login"), {"username": "penilai1", "password": PASSWORD})
        self.assertRedirects(resp, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_login_gagal_menampilkan_pesan(self):
        resp = self.client.post(reverse("accounts:login"), {"username": "penilai1", "password": "salah"})
        self.assertContains(resp, "Nama pengguna atau kata sandi salah")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_lewat_post(self):
        self.client.force_login(self.user)
        resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(resp, reverse("accounts:login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_context_peran_di_template(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.context["peran"], {"admin": False, "penilai": True, "pimpinan": False})


class BuatAkunDemoTest(TestCase):
    def test_tanpa_password_ditolak(self):
        with mock.patch.dict("os.environ", {"DEMO_PASSWORD": ""}):
            with self.assertRaises(CommandError):
                call_command("buat_akun_demo", stdout=StringIO())

    def test_membuat_tiga_akun_dengan_peran(self):
        with mock.patch.dict("os.environ", {"DEMO_PASSWORD": PASSWORD}):
            call_command("buat_akun_demo", stdout=StringIO())
            call_command("buat_akun_demo", stdout=StringIO())  # aman dijalankan ulang
        User = get_user_model()
        self.assertEqual(User.objects.filter(username__endswith="_demo").count(), 3)
        admin = User.objects.get(username="admin_demo")
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.check_password(PASSWORD))
        self.assertEqual(list(admin.groups.values_list("name", flat=True)), [ADMIN])
        self.assertFalse(User.objects.get(username="penilai_demo").is_staff)
