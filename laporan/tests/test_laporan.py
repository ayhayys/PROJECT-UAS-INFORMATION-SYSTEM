from decimal import Decimal
from io import BytesIO, StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from accounts.peran import ADMIN, PENILAI, PIMPINAN
from kriteria.models import Kriteria
from laporan import data
from penilaian import layanan
from penilaian.models import Alternatif, WilayahRT
from penilaian.tests.test_hasil import buat_user, nilai_keluarga


class DataKosongTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        self.client.force_login(buat_user("pimpinan", PIMPINAN))

    def test_halaman_kosong(self):
        respons = self.client.get(reverse("laporan:index"))
        self.assertContains(respons, "Belum ada hasil untuk dilaporkan")
        self.assertNotContains(respons, reverse("laporan:excel"))

    def test_unduh_saat_kosong_kembali_dengan_pesan(self):
        for nama in ("laporan:excel", "laporan:pdf"):
            respons = self.client.get(reverse(nama), follow=True)
            self.assertRedirects(respons, reverse("laporan:index"))
            self.assertContains(respons, "Belum ada hasil perhitungan WP")


class LaporanTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        rentan = Alternatif.objects.create(kode="A001", wilayah_rt=rt)
        mampu = Alternatif.objects.create(kode="A002", wilayah_rt=rt)
        Alternatif.objects.create(kode="A003", wilayah_rt=rt)  # belum dinilai
        nilai_keluarga(rentan, C1=1, C2=5, C3=5, C4=5, C5=1)
        nilai_keluarga(mampu, C1=5, C2=1, C3=1, C4=1, C5=5)
        layanan.hitung_dan_simpan()

    def test_kumpulkan(self):
        lap = data.kumpulkan()
        self.assertEqual([b["kode"] for b in lap.baris], ["A001", "A002"])
        self.assertEqual(lap.baris[0]["nilai"], [1, 5, 5, 5, 1])
        self.assertEqual(lap.belum_berperingkat, 1)
        self.assertAlmostEqual(sum(k["bobot_normal"] for k in lap.kriteria), 1.0)
        self.assertEqual({s["label"].nama: s["jumlah"] for s in lap.sebaran},
                         {"Layak": 1, "Dipertimbangkan": 0, "Tidak Layak": 1})
        self.assertFalse(lap.perlu_hitung_ulang)

    def test_tanda_perlu_hitung_ulang(self):
        Kriteria.objects.filter(kode="C1").update(bobot=Decimal("90"))
        self.assertFalse(data.kumpulkan().perlu_hitung_ulang)  # urutan & R tetap untuk 2 keluarga ekstrem
        nilai_keluarga(Alternatif.objects.get(kode="A001"), C1=5)
        self.assertTrue(data.kumpulkan().perlu_hitung_ulang)

    def test_akses_per_peran(self):
        for nama in ("laporan:index", "laporan:excel", "laporan:pdf"):
            self.client.force_login(buat_user(f"penilai-{nama}", PENILAI))
            self.assertEqual(self.client.get(reverse(nama)).status_code, 403)
        self.client.logout()
        respons = self.client.get(reverse("laporan:index"))
        self.assertEqual(respons.status_code, 302)

    def test_halaman_pimpinan(self):
        self.client.force_login(buat_user("pimpinan", PIMPINAN))
        respons = self.client.get(reverse("laporan:index"))
        self.assertContains(respons, "Unduh Excel")
        self.assertContains(respons, "A001")
        self.assertContains(respons, reverse("laporan:index"))  # menu sidebar muncul

    def test_excel(self):
        self.client.force_login(buat_user("admin", ADMIN))
        respons = self.client.get(reverse("laporan:excel"))
        self.assertEqual(respons.status_code, 200)
        self.assertIn("attachment", respons["Content-Disposition"])
        self.assertIn(".xlsx", respons["Content-Disposition"])
        wb = load_workbook(BytesIO(respons.content))
        self.assertEqual(wb.sheetnames, ["Peringkat", "Bobot Kriteria", "Ringkasan"])
        ws = wb["Peringkat"]
        header = [c.value for c in ws[4]]
        self.assertEqual(header[:3], ["Peringkat", "Kode", "Wilayah"])
        self.assertEqual(header[3:8], ["C1", "C2", "C3", "C4", "C5"])
        self.assertEqual(header[-1], "Label")
        self.assertEqual([c.value for c in ws[5]][:2], [1, "A001"])
        self.assertEqual(ws.max_row, 6)
        self.assertEqual(wb["Bobot Kriteria"].max_row, 4 + Kriteria.objects.aktif().count())

    def test_pdf(self):
        self.client.force_login(buat_user("pimpinan", PIMPINAN))
        respons = self.client.get(reverse("laporan:pdf"))
        self.assertEqual(respons.status_code, 200)
        self.assertEqual(respons["Content-Type"], "application/pdf")
        self.assertTrue(respons.content.startswith(b"%PDF"))


class KolomNamaLaporanTest(TestCase):
    def test_kolom_nama_muncul_jika_ada_nama(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="04")
        nilai_keluarga(Alternatif.objects.create(kode="W001", nama="Budi", wilayah_rt=rt), C1=1, C2=5, C3=5, C4=5, C5=1)
        nilai_keluarga(Alternatif.objects.create(kode="W002", wilayah_rt=rt), C1=5, C2=1, C3=1, C4=1, C5=5)
        layanan.hitung_dan_simpan()
        self.client.force_login(buat_user("pim", PIMPINAN))
        wb = load_workbook(BytesIO(self.client.get(reverse("laporan:excel")).content))
        ws = wb["Peringkat"]
        self.assertEqual([c.value for c in ws[4]][:4], ["Peringkat", "Kode", "Nama", "Wilayah"])
        self.assertEqual(ws["C5"].value, "Budi")
        self.assertEqual(ws.freeze_panes, "E5")
        self.assertTrue(self.client.get(reverse("laporan:pdf")).content.startswith(b"%PDF"))
