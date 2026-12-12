from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.peran import ADMIN, PENILAI, PIMPINAN
from kriteria.models import Kriteria
from penilaian.models import Alternatif, Penilaian, WilayahRT


def buat_user(username, *peran):
    user = get_user_model().objects.create_user(username=username, password="uji-sandi-123")
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


class AksesKriteriaTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        self.c1 = Kriteria.objects.get(kode="C1")
        self.urls = [
            reverse("kriteria:daftar"),
            reverse("kriteria:tambah"),
            reverse("kriteria:ubah", args=[self.c1.pk]),
            reverse("kriteria:hapus", args=[self.c1.pk]),
        ]

    def test_penilai_dan_pimpinan_ditolak(self):
        for peran in (PENILAI, PIMPINAN):
            self.client.force_login(buat_user(f"u_{peran}", peran))
            for url in self.urls:
                self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_tamu_diarahkan_ke_login(self):
        for url in self.urls:
            self.assertEqual(self.client.get(url).status_code, 302, url)


class CrudKriteriaTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        self.client.force_login(buat_user("adm", ADMIN))

    def test_bobot_ternormalisasi_dari_seed(self):
        resp = self.client.get(reverse("kriteria:daftar"))
        bobot = {k.kode: k.bobot_normal for k in resp.context["kriteria"]}
        self.assertEqual(bobot, {"C1": 0.30, "C2": 0.25, "C3": 0.20, "C4": 0.10, "C5": 0.15})
        self.assertEqual(resp.context["total_bobot"], Decimal("100"))

    def test_kriteria_nonaktif_tidak_ikut_dinormalisasi(self):
        Kriteria.objects.filter(kode="C5").update(aktif=False)  # sisa total 85
        resp = self.client.get(reverse("kriteria:daftar"))
        bobot = {k.kode: k.bobot_normal for k in resp.context["kriteria"]}
        self.assertIsNone(bobot["C5"])
        self.assertAlmostEqual(bobot["C1"], 30 / 85)
        self.assertAlmostEqual(sum(v for v in bobot.values() if v is not None), 1.0)

    def test_tambah_kriteria_keenam_tanpa_ubah_kode(self):
        """Skenario demo dosen: menambah satu kriteria lewat halaman."""
        resp = self.client.post(reverse("kriteria:tambah"), {
            "kode": "c6", "nama": "Anggota rentan", "tipe": Kriteria.TIPE_BENEFIT,
            "bobot": "10", "urutan": "6", "aktif": "on",
        }, follow=True)
        self.assertContains(resp, "Kriteria C6 ditambahkan")
        self.assertContains(resp, "Hitung ulang WP")
        c6 = Kriteria.objects.get(kode="C6")  # kode otomatis huruf besar
        self.assertEqual(Kriteria.objects.aktif().count(), 6)
        bobot = {k.kode: k.bobot_normal for k in resp.context["kriteria"]}
        self.assertAlmostEqual(bobot[c6.kode], 10 / 110)

    def test_ubah_bobot(self):
        c1 = Kriteria.objects.get(kode="C1")
        self.client.post(reverse("kriteria:ubah", args=[c1.pk]), {
            "kode": "C1", "nama": c1.nama, "tipe": c1.tipe, "bobot": "40", "urutan": "1", "aktif": "on",
        })
        c1.refresh_from_db()
        self.assertEqual(c1.bobot, Decimal("40"))

    def test_kode_dobel_ditolak(self):
        resp = self.client.post(reverse("kriteria:tambah"), {
            "kode": "C1", "nama": "Dobel", "tipe": Kriteria.TIPE_COST, "bobot": "5", "urutan": "9", "aktif": "on",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("kode"))

    def test_hapus_kriteria_yang_belum_dipakai(self):
        c5 = Kriteria.objects.get(kode="C5")
        self.client.post(reverse("kriteria:hapus", args=[c5.pk]))
        self.assertFalse(Kriteria.objects.filter(kode="C5").exists())

    def test_hapus_kriteria_yang_sudah_dipakai_ditolak(self):
        c1 = Kriteria.objects.get(kode="C1")
        alt = Alternatif.objects.create(kode="D001", wilayah_rt=WilayahRT.objects.create(nomor_rt="01"))
        Penilaian.objects.create(alternatif=alt, kriteria=c1, skala=c1.skala.first())
        resp = self.client.post(reverse("kriteria:hapus", args=[c1.pk]), follow=True)
        self.assertContains(resp, "Nonaktifkan saja")
        self.assertTrue(Kriteria.objects.filter(kode="C1").exists())
        self.assertEqual(Penilaian.objects.count(), 1)

    def test_menu_sidebar_kriteria_muncul_untuk_admin(self):
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, "Kriteria &amp; Bobot")
