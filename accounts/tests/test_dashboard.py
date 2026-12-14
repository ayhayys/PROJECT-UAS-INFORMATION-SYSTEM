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


class StatistikDashboardTest(TestCase):
    """Status WP, sebaran per wilayah, dan tautan langsung ke form penilaian."""

    def setUp(self):
        from io import StringIO

        from django.core.management import call_command

        from penilaian import layanan
        from penilaian.tests.test_hasil import nilai_keluarga

        call_command("seed_awal", stdout=StringIO())
        rt1 = WilayahRT.objects.create(nomor_rt="01")
        rt2 = WilayahRT.objects.create(nomor_rt="02")
        self.rentan = Alternatif.objects.create(kode="A001", wilayah_rt=rt1)
        mampu = Alternatif.objects.create(kode="A002", wilayah_rt=rt2)
        self.belum = Alternatif.objects.create(kode="A003", wilayah_rt=rt2)
        nilai_keluarga(self.rentan, C1=1, C2=5, C3=5, C4=5, C5=1)
        nilai_keluarga(mampu, C1=5, C2=1, C3=1, C4=1, C5=5)
        self.nilai_keluarga = nilai_keluarga
        layanan.hitung_dan_simpan()

    def test_sebaran_per_rt(self):
        from accounts.dashboard import sebaran_per_rt

        data = sebaran_per_rt()
        self.assertEqual([lbl.nama for lbl in data["labels"]], ["Layak", "Dipertimbangkan", "Tidak Layak"])
        self.assertEqual([(str(b["wilayah"]), b["per_label"], b["total"]) for b in data["baris"]],
                         [("RT 01", [1, 0, 0], 1), ("RT 02", [0, 0, 1], 1)])

    def test_status_wp_sesuai_lalu_kedaluwarsa(self):
        self.client.force_login(buat_user("adm", ADMIN))
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, "Hasil WP sesuai data terbaru")
        self.assertContains(resp, "Sebaran per wilayah")
        self.nilai_keluarga(self.rentan, C1=5)  # penilaian berubah, WP belum dihitung ulang
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, "sudah berubah sejak WP terakhir dihitung")
        self.assertContains(resp, "Hitung ulang WP")

    def test_pimpinan_melihat_peringatan_tanpa_tombol_hitung(self):
        self.nilai_keluarga(self.rentan, C1=5)
        self.client.force_login(buat_user("pim", PIMPINAN))
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, "sudah berubah sejak WP terakhir dihitung")
        self.assertNotContains(resp, "Hitung ulang WP")

    def test_penilai_dapat_tautan_ke_form_nilai(self):
        self.client.force_login(buat_user("pen", PENILAI))
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, reverse("penilaian:nilai", args=[self.belum.pk]))
        self.assertNotContains(resp, "Sebaran per wilayah")

    def test_menu_layar_kecil_tersedia(self):
        self.client.force_login(buat_user("pen", PENILAI))
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, '<details class="group bg-brand-900 lg:hidden">', html=False)
