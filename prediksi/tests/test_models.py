from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from kriteria.models import LabelKelayakan
from prediksi.models import MetrikKelas, ModelPrediksi


def buat_model(**kwargs):
    data = {"algoritma": ModelPrediksi.ALGORITMA_MLP, "rasio_uji": Decimal("0.20"), "random_state": 211,
            "akurasi": Decimal("0.9333"), "path_file": "prediksi/artifacts/x.joblib"}
    data.update(kwargs)
    return ModelPrediksi.objects.create(**data)


class ModelPrediksiTest(TestCase):
    def test_str_menampilkan_split(self):
        self.assertEqual(str(buat_model()), "MLP (Backpropagation) 80:20 (rs=211)")

    def test_hanya_satu_model_aktif(self):
        a = buat_model(aktif=True)
        b = buat_model(algoritma=ModelPrediksi.ALGORITMA_DT)
        b.jadikan_aktif()
        a.refresh_from_db()
        self.assertFalse(a.aktif)
        self.assertTrue(b.aktif)
        self.assertEqual(ModelPrediksi.objects.filter(aktif=True).count(), 1)

    def test_metrik_unik_per_label_dan_ikut_terhapus(self):
        model = buat_model()
        label = LabelKelayakan.objects.create(nama="Layak", ambang_min_r=Decimal("0.67"), ambang_max_r=Decimal("1"))
        nilai = {"precision": Decimal("0.9"), "recall": Decimal("0.8"), "f1": Decimal("0.85"), "support": 5}
        MetrikKelas.objects.create(model=model, label=label, **nilai)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MetrikKelas.objects.create(model=model, label=label, **nilai)
        model.delete()
        self.assertFalse(MetrikKelas.objects.exists())
