import itertools
import tempfile
from decimal import Decimal
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import TestCase

from kriteria.models import Kriteria
from penilaian import layanan
from penilaian.models import Alternatif, Penilaian, WilayahRT
from prediksi import pelatihan
from prediksi.models import MetrikKelas, ModelPrediksi


def isi_data_contoh(jumlah=40):
    """Keluarga dengan kombinasi nilai yang beragam, lalu hitung WP supaya semua punya label."""
    call_command("seed_awal", stdout=StringIO())
    rt = WilayahRT.objects.create(nomor_rt="01")
    kriteria = list(Kriteria.objects.aktif().prefetch_related("skala"))
    pilihan = [[s for s in k.skala.all()] for k in kriteria]
    kombinasi = itertools.islice(itertools.product(*pilihan), 0, None, 7)  # sebar, bukan berurutan
    for i, skala_per_kriteria in enumerate(itertools.islice(kombinasi, jumlah)):
        alt = Alternatif.objects.create(kode=f"U{i:03d}", wilayah_rt=rt)
        Penilaian.objects.bulk_create([
            Penilaian(alternatif=alt, kriteria=k, skala=s) for k, s in zip(kriteria, skala_per_kriteria)
        ])
    layanan.hitung_dan_simpan()


class FolderModelSementara(TestCase):
    """Simpan file model test di folder sementara di dalam prediksi/artifacts/."""

    def setUp(self):
        induk = Path(settings.BASE_DIR) / "prediksi" / "artifacts"
        induk.mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=induk)
        patcher = mock.patch.object(pelatihan, "FOLDER_MODEL", Path(self._tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._tmp.cleanup)


class DatasetTest(FolderModelSementara):
    def test_dataset_dari_hasil_wp(self):
        isi_data_contoh()
        ds = pelatihan.siapkan_dataset()
        self.assertEqual(ds["kode_kriteria"], ["C1", "C2", "C3", "C4", "C5"])
        self.assertEqual(len(ds["X"]), 40)
        self.assertEqual(len(ds["X"][0]), 5)
        self.assertGreaterEqual(len(set(ds["y"])), 2)

    def test_menolak_jika_hasil_wp_kedaluwarsa(self):
        isi_data_contoh()
        Kriteria.objects.filter(kode="C1").update(bobot=Decimal("90"))  # label berubah, tapi WP belum dihitung ulang
        with self.assertRaisesMessage(pelatihan.PelatihanGagal, "Hitung ulang WP"):
            pelatihan.siapkan_dataset()

    def test_menolak_jika_data_terlalu_sedikit(self):
        isi_data_contoh(jumlah=6)
        with self.assertRaisesMessage(pelatihan.PelatihanGagal, "Minimal 10"):
            pelatihan.siapkan_dataset()


class LatihTest(FolderModelSementara):
    def setUp(self):
        super().setUp()
        isi_data_contoh()

    def test_latih_empat_kombinasi(self):
        models = pelatihan.latih_semua(random_state=211)
        self.assertEqual(len(models), 4)
        kombinasi = {(m.algoritma, m.rasio_uji) for m in models}
        self.assertEqual(kombinasi, {("mlp", Decimal("0.30")), ("mlp", Decimal("0.20")),
                                     ("dt", Decimal("0.30")), ("dt", Decimal("0.20"))})
        for m in models:
            self.assertTrue(0 <= m.akurasi <= 1)
            self.assertTrue(m.metrik.exists())
            self.assertTrue((Path(settings.BASE_DIR) / m.path_file).exists())
        self.assertEqual(ModelPrediksi.objects.filter(aktif=True).count(), 1)  # yang pertama otomatis aktif

    def test_isi_berkas_model(self):
        model = pelatihan.latih(ModelPrediksi.ALGORITMA_DT, "0.30", 6)
        berkas = pelatihan.muat_berkas(model)
        self.assertEqual(berkas["kode_kriteria"], ["C1", "C2", "C3", "C4", "C5"])
        self.assertEqual(berkas["jumlah_latih"] + berkas["jumlah_uji"], 40)
        self.assertEqual(berkas["jumlah_uji"], 12)  # 30% dari 40
        n = len(berkas["id_label"])
        self.assertEqual(len(berkas["confusion_matrix"]), n)
        self.assertEqual(sum(map(sum, berkas["confusion_matrix"])), 12)
        support = sum(model.metrik.values_list("support", flat=True))
        self.assertEqual(support, 12)
        self.assertEqual(len(berkas["estimator"].predict([[1, 5, 5, 5, 1]])), 1)

    def test_random_state_sama_hasil_sama(self):
        a = pelatihan.latih(ModelPrediksi.ALGORITMA_MLP, "0.20", 95)
        b = pelatihan.latih(ModelPrediksi.ALGORITMA_MLP, "0.20", 95)
        self.assertEqual(a.akurasi, b.akurasi)
        self.assertEqual(pelatihan.muat_berkas(a)["confusion_matrix"], pelatihan.muat_berkas(b)["confusion_matrix"])

    def test_hapus_model_menghapus_file_dan_metrik(self):
        model = pelatihan.latih(ModelPrediksi.ALGORITMA_DT, "0.20", 1)
        path = Path(settings.BASE_DIR) / model.path_file
        pelatihan.hapus_model(model)
        self.assertFalse(path.exists())
        self.assertFalse(MetrikKelas.objects.exists())

    def test_perintah_latih_model(self):
        keluaran = StringIO()
        call_command("latih_model", "--random-state", "245", "--rasio-uji", "0.20", stdout=keluaran)
        self.assertEqual(ModelPrediksi.objects.count(), 2)  # MLP dan DT untuk 80:20
        self.assertIn("akurasi", keluaran.getvalue())


class PerintahGagalTest(TestCase):
    def test_tanpa_data_ditolak(self):
        call_command("seed_awal", stdout=StringIO())
        with self.assertRaises(CommandError):
            call_command("latih_model", "--random-state", "1", stdout=StringIO())
