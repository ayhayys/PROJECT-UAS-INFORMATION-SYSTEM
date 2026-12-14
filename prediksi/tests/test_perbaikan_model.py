from django.urls import reverse
from django.utils import timezone

from accounts.peran import ADMIN
from penilaian import layanan
from penilaian.models import Alternatif, HasilWP
from penilaian.tests.test_hasil import nilai_keluarga
from prediksi import layanan_prediksi, pelatihan
from prediksi.models import ModelPrediksi
from prediksi.tests.test_pelatihan import FolderModelSementara, isi_data_contoh
from prediksi.tests.test_views_model import buat_user


class PeringatanModelTest(FolderModelSementara):
    def setUp(self):
        super().setUp()
        isi_data_contoh()
        self.model = pelatihan.latih("dt", "0.30", 1)

    def test_sesuai_setelah_dilatih(self):
        self.assertIsNone(layanan_prediksi.peringatan_model(self.model))

    def test_hasil_wp_kosong(self):
        Alternatif.objects.all().delete()
        self.assertIn("Belum ada hasil WP", layanan_prediksi.peringatan_model(self.model))

    def test_penilaian_berubah(self):
        nilai_keluarga(Alternatif.objects.first(), C1=5, C2=1)
        self.assertIn("Hitung ulang WP", layanan_prediksi.peringatan_model(self.model))

    def test_wp_dihitung_ulang_setelah_training(self):
        ModelPrediksi.objects.filter(pk=self.model.pk).update(dilatih_pada=timezone.now() - timezone.timedelta(hours=1))
        layanan.hitung_dan_simpan()
        self.model.refresh_from_db()
        self.assertIn("setelah model ini dilatih", layanan_prediksi.peringatan_model(self.model))

    def test_tampil_di_halaman_model_dan_dashboard(self):
        self.client.force_login(buat_user("adm", ADMIN))
        HasilWP.objects.all().delete()
        self.assertContains(self.client.get(reverse("prediksi:model")), "Model aktif perlu dilatih ulang")
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, "Model prediksi perlu dilatih ulang")
        self.assertContains(resp, "Hitung WP sekarang")


class RapikanModelTest(FolderModelSementara):
    def setUp(self):
        super().setUp()
        isi_data_contoh()
        self.client.force_login(buat_user("adm", ADMIN))

    def test_hapus_tidak_aktif_dan_satu_terbaik(self):
        pelatihan.latih_semua(1)
        pelatihan.latih_semua(1)  # duplikat dengan akurasi sama
        resp = self.client.get(reverse("prediksi:model"))
        self.assertEqual(resp.content.decode().count(">terbaik<"), 1)
        self.assertContains(resp, "data-konfirmasi")
        self.client.post(reverse("prediksi:hapus_tidak_aktif"))
        self.assertEqual(list(ModelPrediksi.objects.values_list("aktif", flat=True)), [True])


class HalamanPublikTest(FolderModelSementara):
    def setUp(self):
        super().setUp()
        isi_data_contoh()
        pelatihan.latih("dt", "0.30", 1)

    def test_navigasi_menandai_halaman_aktif(self):
        resp = self.client.get(reverse("prediksi:cek"))
        self.assertContains(resp, 'aria-current="page">Cek Kelayakan</a>', html=False)
        self.assertNotContains(resp, 'aria-current="page">Beranda</a>', html=False)
        self.assertContains(resp, "Kelompok 4")  # footer

    def test_hasil_menampilkan_jawaban_dan_langkah(self):
        from kriteria.models import Kriteria, SkalaKriteria
        isian = {f"kriteria_{k.pk}": SkalaKriteria.objects.filter(kriteria=k).order_by("nilai").first().pk
                 for k in Kriteria.objects.aktif()}
        resp = self.client.post(reverse("prediksi:cek"), isian)
        self.assertContains(resp, "Jawaban Anda")
        self.assertContains(resp, "Langkah berikutnya")
        self.assertNotContains(resp, "Bobot")

    def test_halaman_404_sendiri(self):
        resp = self.client.get("/tidak-ada-halaman-ini/")
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "Halaman tidak ditemukan", status_code=404)
