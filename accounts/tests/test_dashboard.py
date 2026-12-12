from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts import menu
from accounts.menu import ItemMenu, menu_untuk
from accounts.peran import ADMIN, PENILAI, PIMPINAN
from kriteria.models import Kriteria, LabelKelayakan, SkalaKriteria
from penilaian.models import Alternatif, HasilWP, Penilaian, WilayahRT

PASSWORD = "uji-sandi-123"


def buat_user(username, *peran, **extra):
    user = get_user_model().objects.create_user(username=username, password=PASSWORD, **extra)
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


class MenuSidebarTest(TestCase):
    def label_menu(self, user):
        request = RequestFactory().get("/dashboard/")
        request.user = user
        request.resolver_match = None
        return [item["label"] for item in menu_untuk(request)]

    def test_dashboard_tampil_untuk_semua_peran(self):
        for username, peran in (("a", ADMIN), ("p", PENILAI), ("m", PIMPINAN)):
            self.assertEqual(self.label_menu(buat_user(username, peran))[0], "Dashboard")

    def test_menu_modul_belum_ada_tidak_tampil(self):
        # Menu yang URL-nya belum dibuat tidak boleh muncul walau peran cocok
        tiruan = ItemMenu("Modul Belum Ada", "belum_ada:index", (ADMIN,), "belum_ada:")
        with mock.patch("accounts.menu.MENU", [*menu.MENU, tiruan]):
            self.assertNotIn("Modul Belum Ada", self.label_menu(buat_user("a", ADMIN)))


class DashboardTest(TestCase):
    def setUp(self):
        self.rt = WilayahRT.objects.create(nomor_rt="01")
        self.c1 = Kriteria.objects.create(kode="C1", nama="Penghasilan", tipe=Kriteria.TIPE_COST, bobot=Decimal("30"))
        self.s1 = SkalaKriteria.objects.create(kriteria=self.c1, nilai=2, keterangan="Rp1-2 jt")
        self.layak = LabelKelayakan.objects.create(nama="Layak", ambang_min_r=Decimal("0.67"), ambang_max_r=Decimal("1"))
        self.a1 = Alternatif.objects.create(kode="D001", wilayah_rt=self.rt)
        self.a2 = Alternatif.objects.create(kode="D002", wilayah_rt=self.rt)
        Penilaian.objects.create(alternatif=self.a1, kriteria=self.c1, skala=self.s1)
        HasilWP.objects.create(alternatif=self.a1, nilai_s=1.1, nilai_v=0.6, nilai_r=0.8, peringkat=1,
                               label=self.layak, dihitung_pada=timezone.now())

    def test_tamu_diarahkan_ke_login(self):
        resp = self.client.get(reverse("dashboard"))
        self.assertRedirects(resp, f"{reverse('accounts:login')}?next={reverse('dashboard')}", fetch_redirect_response=False)

    def test_user_tanpa_peran_ditolak(self):
        self.client.force_login(buat_user("tanpa"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 403)

    def test_login_diarahkan_ke_dashboard(self):
        buat_user("pen", PENILAI)
        resp = self.client.post(reverse("accounts:login"), {"username": "pen", "password": PASSWORD})
        self.assertRedirects(resp, reverse("dashboard"), fetch_redirect_response=False)

    def test_penilai_melihat_progres_tanpa_peringkat(self):
        self.client.force_login(buat_user("pen", PENILAI))
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, "Progres penilaian")
        self.assertContains(resp, "1 dari 2 keluarga dinilai lengkap")
        self.assertContains(resp, "D002")  # belum dinilai
        self.assertNotContains(resp, "10 peringkat teratas")

    def test_pimpinan_melihat_peringkat_tanpa_progres(self):
        self.client.force_login(buat_user("pim", PIMPINAN))
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, "10 peringkat teratas")
        self.assertContains(resp, "Sebaran label kelayakan")
        self.assertNotContains(resp, "Progres penilaian")

    def test_admin_melihat_semua(self):
        self.client.force_login(buat_user("adm", ADMIN))
        resp = self.client.get(reverse("dashboard"))
        for teks in ("Progres penilaian", "10 peringkat teratas", "Model aktif"):
            self.assertContains(resp, teks)
