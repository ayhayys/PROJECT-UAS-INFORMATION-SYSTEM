from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.menu import menu_untuk
from accounts.peran import ADMIN, PENILAI, PIMPINAN

PASSWORD = "uji-sandi-123"
SANDI_BARU = "Sandi-Baru-Kuat-2026"


def buat_user(username, *peran, **extra):
    user = get_user_model().objects.create_user(username=username, password=PASSWORD, **extra)
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


class MenuPenggunaTest(TestCase):
    def test_menu_pengguna_hanya_untuk_admin(self):
        request = RequestFactory().get("/dashboard/")
        request.resolver_match = None
        for user, harap in ((buat_user("a", ADMIN), True), (buat_user("p", PENILAI), False), (buat_user("m", PIMPINAN), False)):
            request.user = user
            self.assertEqual("Pengguna" in [i["label"] for i in menu_untuk(request)], harap)


class KelolaPenggunaTest(TestCase):
    def setUp(self):
        self.admin = buat_user("adm", ADMIN, first_name="Admin")
        self.client.force_login(self.admin)

    def test_hanya_admin_yang_bisa_akses(self):
        self.client.force_login(buat_user("pen", PENILAI))
        for url in (reverse("accounts:pengguna_daftar"), reverse("accounts:pengguna_tambah")):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_daftar_dan_pencarian(self):
        buat_user("budi", PENILAI, first_name="Budi")
        resp = self.client.get(reverse("accounts:pengguna_daftar"), {"q": "bud"})
        self.assertContains(resp, "budi")
        self.assertNotContains(resp, ">adm<")

    def test_tambah_pengguna_dengan_peran(self):
        resp = self.client.post(reverse("accounts:pengguna_tambah"), {
            "first_name": "Siti", "username": "siti", "peran": Group.objects.get(name=PENILAI).pk,
            "password1": SANDI_BARU, "password2": SANDI_BARU,
        })
        self.assertRedirects(resp, reverse("accounts:pengguna_daftar"), fetch_redirect_response=False)
        siti = get_user_model().objects.get(username="siti")
        self.assertTrue(siti.check_password(SANDI_BARU))
        self.assertEqual(list(siti.groups.values_list("name", flat=True)), [PENILAI])
        self.assertFalse(siti.is_staff)

    def test_tambah_ditolak_jika_sandi_tidak_sama(self):
        resp = self.client.post(reverse("accounts:pengguna_tambah"), {
            "first_name": "Siti", "username": "siti", "peran": Group.objects.get(name=PENILAI).pk,
            "password1": SANDI_BARU, "password2": "beda",
        })
        self.assertContains(resp, "Kedua kata sandi tidak sama")
        self.assertFalse(get_user_model().objects.filter(username="siti").exists())

    def test_ubah_peran_dan_nonaktifkan(self):
        target = buat_user("pen", PENILAI, first_name="Pen")
        resp = self.client.post(reverse("accounts:pengguna_ubah", args=[target.pk]), {
            "first_name": "Pen", "username": "pen", "peran": Group.objects.get(name=PIMPINAN).pk,
        })  # is_active tidak dicentang = nonaktif
        self.assertRedirects(resp, reverse("accounts:pengguna_daftar"), fetch_redirect_response=False)
        target.refresh_from_db()
        self.assertFalse(target.is_active)
        self.assertEqual(list(target.groups.values_list("name", flat=True)), [PIMPINAN])

    def test_admin_tidak_bisa_mengunci_diri_sendiri(self):
        resp = self.client.post(reverse("accounts:pengguna_ubah", args=[self.admin.pk]), {
            "first_name": "Admin", "username": "adm", "peran": Group.objects.get(name=PENILAI).pk,
        })
        self.assertContains(resp, "tidak bisa menonaktifkan akun sendiri")
        self.assertContains(resp, "tidak bisa melepas peran Admin")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_atur_ulang_sandi(self):
        target = buat_user("pen", PENILAI)
        resp = self.client.post(reverse("accounts:pengguna_sandi", args=[target.pk]), {
            "new_password1": SANDI_BARU, "new_password2": SANDI_BARU,
        })
        self.assertRedirects(resp, reverse("accounts:pengguna_daftar"), fetch_redirect_response=False)
        target.refresh_from_db()
        self.assertTrue(target.check_password(SANDI_BARU))

    def test_superuser_tidak_bisa_diubah_dari_halaman_ini(self):
        su = buat_user("root", is_superuser=True)
        self.assertEqual(self.client.get(reverse("accounts:pengguna_ubah", args=[su.pk])).status_code, 404)


class GantiSandiSendiriTest(TestCase):
    def test_ganti_sandi_tetap_login(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Group

        from accounts.peran import PENILAI
        user = get_user_model().objects.create_user(username="pen", password="sandi-lama-123")
        user.groups.set(Group.objects.filter(name=PENILAI))
        self.client.force_login(user)
        url = reverse("accounts:sandi_saya")
        resp = self.client.post(url, {"old_password": "salah", "new_password1": "Sandi-Baru-789", "new_password2": "Sandi-Baru-789"})
        self.assertContains(resp, "Kata sandi lama salah")
        resp = self.client.post(url, {"old_password": "sandi-lama-123", "new_password1": "Sandi-Baru-789", "new_password2": "Sandi-Baru-789"})
        self.assertRedirects(resp, reverse("dashboard"))
        user.refresh_from_db()
        self.assertTrue(user.check_password("Sandi-Baru-789"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)  # sesi tidak terputus

    def test_tamu_diarahkan_ke_login(self):
        self.assertEqual(self.client.get(reverse("accounts:sandi_saya")).status_code, 302)
