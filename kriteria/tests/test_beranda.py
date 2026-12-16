from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from kriteria.models import Kriteria


class BerandaTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())

    def test_kartu_dari_kriteria_aktif(self):
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([k.kode for k in resp.context["kriteria"]], ["C1", "C2", "C3", "C4", "C5"])
        self.assertContains(resp, "Penghasilan keluarga per bulan")
        self.assertContains(resp, "data-kartu", count=5)
        self.assertContains(resp, "<dialog", count=5)
        self.assertContains(resp, " / 05")

    def test_kriteria_baru_langsung_menjadi_kartu(self):
        Kriteria.objects.create(kode="C6", nama="Anggota rentan", tipe=Kriteria.TIPE_BENEFIT, bobot=Decimal("10"), urutan=6)
        Kriteria.objects.filter(kode="C5").update(aktif=False)
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, "Anggota rentan")
        self.assertNotContains(resp, "Kepemilikan aset")
        self.assertContains(resp, "data-kartu", count=5)

    def test_bobot_tidak_ditampilkan_di_halaman_publik(self):
        resp = self.client.get(reverse("home"))
        for bobot in ("30.00", "25.00", "Bobot"):
            self.assertNotContains(resp, bobot)

    def test_tautan_utama(self):
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, reverse("prediksi:cek"))
        self.assertContains(resp, reverse("accounts:login"))
        self.assertContains(resp, "js/beranda.js")

    def test_tanpa_kriteria_tidak_error(self):
        Kriteria.objects.all().delete()
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, "data-carousel")

    def test_aset_landing_tersedia(self):
        statis = Path(settings.BASE_DIR) / "static"
        for berkas in ("js/beranda.js", "fonts/oswald-latin-wght.woff2", "fonts/inter-latin-wght.woff2",
                       "fonts/OFL-oswald.txt", "fonts/OFL-inter.txt"):
            self.assertTrue((statis / berkas).exists(), berkas)


class IsiBerandaTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())

    def test_bagian_informasi_lengkap(self):
        resp = self.client.get(reverse("home"))
        for id_bagian in ("tentang", "alur", "label", "cek-mandiri", "privasi", "faq", "metode"):
            self.assertContains(resp, f'id="{id_bagian}"')
        self.assertContains(resp, "Apakah hasil Cek Kelayakan sama dengan keputusan resmi?")
        self.assertContains(resp, 'href="/#faq"')

    def test_label_dibaca_dari_database(self):
        from kriteria.models import LabelKelayakan
        LabelKelayakan.objects.filter(nama="Layak").update(nama="Prioritas")
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, "Prioritas")
        self.assertContains(resp, "Skor 0,67")  # ambang dari database, bukan teks tetap


class RingkasanHasilBerandaTest(TestCase):
    """Beranda publik hanya menampilkan jumlah per label, tidak pernah kode, nama, atau skor keluarga."""

    def setUp(self):
        call_command("seed_awal", stdout=StringIO())

    def test_tersembunyi_jika_belum_ada_hasil(self):
        self.assertNotContains(self.client.get(reverse("home")), 'id="ringkasan"')

    def test_hanya_angka_agregat(self):
        from penilaian import layanan
        from penilaian.models import Alternatif, WilayahRT
        from penilaian.tests.test_hasil import nilai_keluarga

        rt = WilayahRT.objects.create(nomor_rt="04")
        nilai_keluarga(Alternatif.objects.create(kode="W001", nama="Budi Santoso", wilayah_rt=rt), C1=1, C2=5, C3=5, C4=5, C5=1)
        nilai_keluarga(Alternatif.objects.create(kode="W002", nama="Siti Aminah", wilayah_rt=rt), C1=5, C2=1, C3=1, C4=1, C5=5)
        layanan.hitung_dan_simpan()

        resp = self.client.get(reverse("home"))
        self.assertContains(resp, 'id="ringkasan"')
        self.assertEqual(resp.context["ringkasan"]["total"], 2)
        self.assertEqual({b["label"].nama: b["jumlah"] for b in resp.context["ringkasan"]["baris"]},
                         {"Layak": 1, "Dipertimbangkan": 0, "Tidak Layak": 1})
        for rahasia in ("W001", "W002", "Budi Santoso", "Siti Aminah"):
            self.assertNotContains(resp, rahasia)
