"""Kolom nama, pencarian, halaman, keputusan narasumber massal, dan jejak perhitungan WP."""
from io import StringIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.peran import ADMIN, PENILAI, PIMPINAN
from kriteria.models import Kriteria, LabelKelayakan
from penilaian.models import Alternatif, HasilWP, WilayahRT
from penilaian.tests.test_hasil import buat_user, nilai_keluarga

CSV_NAMA = (
    "kode,nama,rt,penghasilan_rp,tanggungan,kondisi_rumah,pekerjaan_kk,aset\n"
    "W001,Budi  Santoso,RT 04,850000,5,Permanen,Karyawan kontrak,Motor saja\n"
    "W002,Siti Aminah,RT 04,3500000,4,Semi permanen,Usaha kecil,Tidak punya\n"
)


class KolomNamaDanPencarianTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        self.rt = WilayahRT.objects.create(nomor_rt="04")
        self.client.force_login(buat_user("pen", PENILAI))

    def impor(self, isi, kolom_nama="nama"):
        self.client.post(reverse("penilaian:impor_unggah"),
                         {"berkas": SimpleUploadedFile("data.csv", isi.encode(), content_type="text/csv")})
        tebakan = self.client.get(reverse("penilaian:impor_petakan")).context["tebakan"]
        post = {"kolom_kode": "kode", "kolom_rt": "rt", "kolom_nama": kolom_nama}
        post.update({f"kolom_{pk}": kol for pk, kol in tebakan["kriteria"].items()})
        self.client.post(reverse("penilaian:impor_petakan"), post)
        return self.client.post(reverse("penilaian:impor_pratinjau"))

    def test_import_dengan_kolom_nama(self):
        self.assertEqual(self.client.get(reverse("penilaian:impor_petakan")).status_code, 302)  # belum unggah
        self.client.post(reverse("penilaian:impor_unggah"),
                         {"berkas": SimpleUploadedFile("data.csv", CSV_NAMA.encode(), content_type="text/csv")})
        self.assertEqual(self.client.get(reverse("penilaian:impor_petakan")).context["tebakan"]["nama"], "nama")
        self.impor(CSV_NAMA)
        self.assertEqual(Alternatif.objects.get(kode="W001").nama, "Budi Santoso")  # spasi ganda dirapikan

    def test_import_tanpa_kolom_nama_tidak_menghapus_nama_lama(self):
        self.impor(CSV_NAMA)
        self.impor(CSV_NAMA, kolom_nama="")
        self.assertEqual(Alternatif.objects.get(kode="W002").nama, "Siti Aminah")

    def test_cari_berdasarkan_nama_dan_halaman(self):
        for i in range(30):
            Alternatif.objects.create(kode=f"K{i:03d}", nama=f"Warga {i}", wilayah_rt=self.rt)
        Alternatif.objects.create(kode="X001", nama="Budi Santoso", wilayah_rt=self.rt)
        resp = self.client.get(reverse("penilaian:alternatif"), {"q": "budi"})
        self.assertEqual([a.kode for a in resp.context["alternatif"]], ["X001"])
        resp = self.client.get(reverse("penilaian:alternatif"))
        self.assertEqual(len(resp.context["alternatif"]), 25)
        self.assertContains(resp, "Halaman 1 dari 2")
        resp = self.client.get(reverse("penilaian:alternatif"), {"page": 2})
        self.assertEqual(len(resp.context["alternatif"]), 6)

    def test_form_tambah_dengan_nama(self):
        resp = self.client.post(reverse("penilaian:alternatif_tambah"),
                                {"kode": "w010", "nama": " Ani ", "nomor_rt": "04", "label_narasumber": ""})
        self.assertRedirects(resp, reverse("penilaian:alternatif"))
        alt = Alternatif.objects.get(kode="W010")
        self.assertEqual((alt.nama, str(alt)), ("Ani", "W010 · Ani"))


class NarasumberMassalTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        self.a1 = Alternatif.objects.create(kode="A001", wilayah_rt=rt)
        self.a2 = Alternatif.objects.create(kode="A002", wilayah_rt=rt)
        self.layak = LabelKelayakan.objects.get(nama="Layak")

    def test_simpan_sekaligus(self):
        self.client.force_login(buat_user("pen", PENILAI))
        resp = self.client.post(reverse("penilaian:narasumber"),
                                {f"label_{self.a1.pk}": self.layak.pk, f"label_{self.a2.pk}": ""}, follow=True)
        self.assertContains(resp, "1 keluarga berubah")
        self.a1.refresh_from_db()
        self.assertEqual(self.a1.label_narasumber, self.layak)
        # Dikosongkan lagi
        self.client.post(reverse("penilaian:narasumber"), {f"label_{self.a1.pk}": ""})
        self.a1.refresh_from_db()
        self.assertIsNone(self.a1.label_narasumber)

    def test_pimpinan_tidak_boleh(self):
        self.client.force_login(buat_user("pim", PIMPINAN))
        self.assertEqual(self.client.get(reverse("penilaian:narasumber")).status_code, 403)


class JejakHitungTest(TestCase):
    def test_dihitung_oleh_tercatat_dan_tampil(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        nilai_keluarga(Alternatif.objects.create(kode="A001", nama="Budi", wilayah_rt=rt), C1=1, C2=5, C3=5, C4=5, C5=1)
        nilai_keluarga(Alternatif.objects.create(kode="A002", wilayah_rt=rt), C1=5, C2=1, C3=1, C4=1, C5=5)
        admin = buat_user("adm", ADMIN)
        self.client.force_login(admin)
        self.client.post(reverse("penilaian:hitung"))
        self.assertTrue(all(h.dihitung_oleh == admin for h in HasilWP.objects.all()))
        resp = self.client.get(reverse("penilaian:hasil"), {"q": "budi"})
        self.assertContains(resp, "oleh adm")
        self.assertEqual([h.alternatif.kode for h in resp.context["hasil"]], ["A001"])
        # Penilaian berubah -> peringatan di halaman hasil
        nilai_keluarga(Alternatif.objects.get(kode="A002"), C1=1)
        self.assertContains(self.client.get(reverse("penilaian:hasil")), "sudah berubah sejak WP terakhir dihitung")

    def test_form_nilai_menampilkan_penilai_terakhir(self):
        call_command("seed_awal", stdout=StringIO())
        alt = Alternatif.objects.create(kode="A001", wilayah_rt=WilayahRT.objects.create(nomor_rt="01"))
        pen = buat_user("pen", PENILAI)
        self.client.force_login(pen)
        k = Kriteria.objects.get(kode="C1")
        self.client.post(reverse("penilaian:nilai", args=[alt.pk]), {f"kriteria_{k.pk}": k.skala.get(nilai=1).pk})
        self.assertContains(self.client.get(reverse("penilaian:nilai", args=[alt.pk])), "oleh pen")
