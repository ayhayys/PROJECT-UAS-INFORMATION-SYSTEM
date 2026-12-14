from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.peran import ADMIN, PENILAI, PIMPINAN
from kriteria.models import Kriteria, LabelKelayakan
from penilaian import layanan
from penilaian.models import Alternatif, HasilWP, Penilaian, WilayahRT


def buat_user(username, *peran):
    user = get_user_model().objects.create_user(username=username, password="uji-sandi-123")
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


def nilai_keluarga(alternatif, **per_kode):
    """per_kode: C1=1, C2=5, ... (nilai skala)."""
    for kode, nilai in per_kode.items():
        k = Kriteria.objects.get(kode=kode)
        Penilaian.objects.update_or_create(alternatif=alternatif, kriteria=k, defaults={"skala": k.skala.get(nilai=nilai)})


class LayananWPTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        self.rentan = Alternatif.objects.create(kode="A001", wilayah_rt=rt)
        self.mampu = Alternatif.objects.create(kode="A002", wilayah_rt=rt)
        self.belum = Alternatif.objects.create(kode="A003", wilayah_rt=rt)
        nilai_keluarga(self.rentan, C1=1, C2=5, C3=5, C4=5, C5=1)   # paling rentan -> R = 1
        nilai_keluarga(self.mampu, C1=5, C2=1, C3=1, C4=1, C5=5)    # paling mampu -> R = 0
        nilai_keluarga(self.belum, C1=1)                              # belum lengkap

    def test_hitung_dan_simpan(self):
        ringkasan = layanan.hitung_dan_simpan()
        self.assertEqual((ringkasan["jumlah"], ringkasan["belum_lengkap"]), (2, 1))
        rentan, mampu = HasilWP.objects.get(alternatif=self.rentan), HasilWP.objects.get(alternatif=self.mampu)
        self.assertAlmostEqual(rentan.nilai_r, 1.0)
        self.assertAlmostEqual(mampu.nilai_r, 0.0)
        self.assertEqual((rentan.peringkat, mampu.peringkat), (1, 2))
        self.assertEqual((rentan.label.nama, mampu.label.nama), ("Layak", "Tidak Layak"))
        self.assertAlmostEqual(rentan.nilai_v + mampu.nilai_v, 1.0)
        self.assertFalse(HasilWP.objects.filter(alternatif=self.belum).exists())

    def test_hitung_ulang_mengganti_bukan_menambah(self):
        layanan.hitung_dan_simpan()
        nilai_keluarga(self.belum, C2=3, C3=3, C4=3, C5=3)  # sekarang lengkap
        layanan.hitung_dan_simpan()
        self.assertEqual(HasilWP.objects.count(), 3)

    def test_bobot_berubah_mengubah_hasil(self):
        nilai_keluarga(self.belum, C2=3, C3=3, C4=3, C5=3)
        layanan.hitung_dan_simpan()
        sebelum = HasilWP.objects.get(alternatif=self.belum).nilai_r
        Kriteria.objects.filter(kode="C1").update(bobot=Decimal("60"))
        layanan.hitung_dan_simpan()
        self.assertNotAlmostEqual(HasilWP.objects.get(alternatif=self.belum).nilai_r, sebelum)

    def test_kriteria_baru_tanpa_skala_menggagalkan(self):
        Kriteria.objects.create(kode="C6", nama="Baru", tipe=Kriteria.TIPE_BENEFIT, bobot=Decimal("5"), urutan=6)
        with self.assertRaisesMessage(layanan.PerhitunganGagal, "C6"):
            layanan.hitung_dan_simpan()

    def test_ambang_berubah_mengubah_label(self):
        nilai_keluarga(self.belum, C2=3, C3=3, C4=3, C5=3)
        layanan.hitung_dan_simpan()
        r = HasilWP.objects.get(alternatif=self.belum).nilai_r
        LabelKelayakan.objects.filter(nama="Dipertimbangkan").update(ambang_max_r=Decimal(str(round(r - 0.01, 3))))
        LabelKelayakan.objects.filter(nama="Layak").update(ambang_min_r=Decimal(str(round(r - 0.01, 3))))
        layanan.hitung_dan_simpan()
        self.assertEqual(HasilWP.objects.get(alternatif=self.belum).label.nama, "Layak")


class HalamanHasilTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        nilai_keluarga(Alternatif.objects.create(kode="A001", wilayah_rt=rt), C1=1, C2=5, C3=5, C4=5, C5=1)
        nilai_keluarga(Alternatif.objects.create(kode="A002", wilayah_rt=rt), C1=5, C2=1, C3=1, C4=1, C5=5)

    def test_admin_menghitung_lewat_tombol(self):
        self.client.force_login(buat_user("adm", ADMIN))
        resp = self.client.post(reverse("penilaian:hitung"), follow=True)
        self.assertContains(resp, "WP dihitung untuk 2 keluarga")
        self.assertEqual([h.alternatif.kode for h in resp.context["hasil"]], ["A001", "A002"])

    def test_pimpinan_boleh_melihat_tapi_tidak_menghitung(self):
        self.client.force_login(buat_user("pim", PIMPINAN))
        self.assertEqual(self.client.get(reverse("penilaian:hasil")).status_code, 200)
        self.assertEqual(self.client.post(reverse("penilaian:hitung")).status_code, 403)
        self.assertNotContains(self.client.get(reverse("penilaian:hasil")), f'action="{reverse("penilaian:hitung")}"')

    def test_penilai_tidak_boleh_melihat_hasil(self):
        self.client.force_login(buat_user("pen", PENILAI))
        self.assertEqual(self.client.get(reverse("penilaian:hasil")).status_code, 403)

    def test_filter_label(self):
        layanan.hitung_dan_simpan()
        self.client.force_login(buat_user("adm", ADMIN))
        layak = LabelKelayakan.objects.get(nama="Layak")
        resp = self.client.get(reverse("penilaian:hasil"), {"label": layak.pk})
        self.assertEqual([h.alternatif.kode for h in resp.context["hasil"]], ["A001"])

    def test_hitung_wajib_post(self):
        self.client.force_login(buat_user("adm", ADMIN))
        self.assertEqual(self.client.get(reverse("penilaian:hitung")).status_code, 405)


class HasilKedaluwarsaTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        self.a1 = Alternatif.objects.create(kode="A001", wilayah_rt=rt)
        self.a2 = Alternatif.objects.create(kode="A002", wilayah_rt=rt)
        nilai_keluarga(self.a1, C1=1, C2=5, C3=5, C4=5, C5=1)
        nilai_keluarga(self.a2, C1=3, C2=3, C3=3, C4=3, C5=3)

    def test_belum_ada_hasil_tidak_dianggap_kedaluwarsa(self):
        self.assertFalse(layanan.hasil_kedaluwarsa())

    def test_sesuai_setelah_dihitung(self):
        layanan.hitung_dan_simpan()
        self.assertFalse(layanan.hasil_kedaluwarsa())

    def test_penilaian_berubah(self):
        layanan.hitung_dan_simpan()
        nilai_keluarga(self.a2, C1=1)
        self.assertTrue(layanan.hasil_kedaluwarsa())

    def test_keluarga_baru_dinilai_lengkap(self):
        layanan.hitung_dan_simpan()
        baru = Alternatif.objects.create(kode="A003", wilayah_rt=self.a1.wilayah_rt)
        nilai_keluarga(baru, C1=5, C2=1, C3=1, C4=1, C5=5)
        self.assertTrue(layanan.hasil_kedaluwarsa())
