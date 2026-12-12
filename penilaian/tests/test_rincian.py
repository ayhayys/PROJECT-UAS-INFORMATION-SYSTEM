from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.peran import ADMIN, PIMPINAN
from kriteria.models import Kriteria, LabelKelayakan
from penilaian import layanan
from penilaian.models import Alternatif, HasilWP, Penilaian, WilayahRT


def buat_user(username, *peran):
    user = get_user_model().objects.create_user(username=username, password="uji-sandi-123")
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


def nilai_keluarga(alternatif, **per_kode):
    for kode, nilai in per_kode.items():
        k = Kriteria.objects.get(kode=kode)
        Penilaian.objects.update_or_create(alternatif=alternatif, kriteria=k, defaults={"skala": k.skala.get(nilai=nilai)})


class RincianTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        self.a1 = Alternatif.objects.create(kode="A001", wilayah_rt=rt)
        self.a2 = Alternatif.objects.create(kode="A002", wilayah_rt=rt)
        self.a3 = Alternatif.objects.create(kode="A003", wilayah_rt=rt)
        nilai_keluarga(self.a1, C1=1, C2=5, C3=5, C4=5, C5=1)
        nilai_keluarga(self.a2, C1=5, C2=1, C3=1, C4=1, C5=5)
        nilai_keluarga(self.a3, C1=2, C2=4, C3=3, C4=4, C5=1)
        layanan.hitung_dan_simpan()

    def test_rincian_cocok_dengan_hasil_tersimpan(self):
        rinci = layanan.rincian(self.a3)
        simpan = HasilWP.objects.get(alternatif=self.a3)
        self.assertAlmostEqual(rinci["s"], simpan.nilai_s)
        self.assertAlmostEqual(rinci["v"], simpan.nilai_v)
        self.assertAlmostEqual(rinci["r"], simpan.nilai_r)
        self.assertEqual(rinci["peringkat"], simpan.peringkat)
        # S = hasil kali kolom x^pangkat
        hasil_kali = 1.0
        for b in rinci["baris"]:
            hasil_kali *= b["hasil_pangkat"]
        self.assertAlmostEqual(hasil_kali, rinci["s"])
        self.assertEqual([b["kriteria"].kode for b in rinci["baris"]], ["C1", "C2", "C3", "C4", "C5"])
        self.assertLess(rinci["baris"][0]["pangkat"], 0)  # C1 cost -> pangkat negatif

    def test_halaman_rincian_untuk_pimpinan(self):
        self.client.force_login(buat_user("pim", PIMPINAN))
        resp = self.client.get(reverse("penilaian:hasil_detail", args=[self.a3.pk]))
        self.assertContains(resp, "Rincian perhitungan A003")
        self.assertContains(resp, "dari 3 keluarga")
        self.assertFalse(resp.context["beda"])

    def test_peringatan_jika_data_berubah_setelah_dihitung(self):
        nilai_keluarga(self.a3, C1=5)
        self.client.force_login(buat_user("adm", ADMIN))
        resp = self.client.get(reverse("penilaian:hasil_detail", args=[self.a3.pk]))
        self.assertTrue(resp.context["beda"])
        self.assertContains(resp, "Data berubah sejak WP terakhir disimpan")

    def test_keluarga_belum_lengkap(self):
        rt = WilayahRT.objects.get(nomor_rt="01")
        baru = Alternatif.objects.create(kode="A004", wilayah_rt=rt)
        self.client.force_login(buat_user("adm", ADMIN))
        resp = self.client.get(reverse("penilaian:hasil_detail", args=[baru.pk]))
        self.assertContains(resp, "belum dinilai lengkap")


class PratinjauAmbangTest(TestCase):
    def test_sebaran_dengan_ambang(self):
        labels = ["Tidak", "Pertimbangkan", "Layak"]
        hasil = layanan.sebaran_dengan_ambang([(labels[0], 0.0), (labels[1], 0.3), (labels[2], 0.7)],
                                              [0.0, 0.29, 0.3, 0.5, 0.7, 1.0])
        self.assertEqual([h["jumlah"] for h in hasil], [2, 2, 2])
        self.assertEqual(hasil[2]["max"], 1.0)

    def test_halaman_pratinjau(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        for kode, nilai in (("A1", dict(C1=1, C2=5, C3=5, C4=5, C5=1)), ("A2", dict(C1=5, C2=1, C3=1, C4=1, C5=5))):
            nilai_keluarga(Alternatif.objects.create(kode=kode, wilayah_rt=rt), **nilai)
        layanan.hitung_dan_simpan()
        self.client.force_login(buat_user("adm", ADMIN))
        dip, layak = LabelKelayakan.objects.get(nama="Dipertimbangkan"), LabelKelayakan.objects.get(nama="Layak")
        resp = self.client.get(reverse("penilaian:pratinjau_ambang"), {f"batas_{dip.pk}": "0.2", f"batas_{layak.pk}": "0.9"})
        self.assertEqual([s["jumlah"] for s in resp.context["sebaran"]], [1, 0, 1])
        # tidak menyimpan apa pun
        self.assertEqual(float(LabelKelayakan.objects.get(nama="Layak").ambang_min_r), 0.67)

    def test_batas_tidak_urut_ditolak(self):
        call_command("seed_awal", stdout=StringIO())
        self.client.force_login(buat_user("adm", ADMIN))
        dip, layak = LabelKelayakan.objects.get(nama="Dipertimbangkan"), LabelKelayakan.objects.get(nama="Layak")
        resp = self.client.get(reverse("penilaian:pratinjau_ambang"), {f"batas_{dip.pk}": "0.8", f"batas_{layak.pk}": "0.5"})
        self.assertContains(resp, "naik berurutan")

    def test_hanya_admin(self):
        self.client.force_login(buat_user("pim", PIMPINAN))
        self.assertEqual(self.client.get(reverse("penilaian:pratinjau_ambang")).status_code, 403)
