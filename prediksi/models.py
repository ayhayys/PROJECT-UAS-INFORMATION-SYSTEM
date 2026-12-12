from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction

from kriteria.models import LabelKelayakan

PROPORSI = [MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))]


class ModelPrediksi(models.Model):
    """Riwayat satu kali training. File modelnya disimpan dengan joblib di prediksi/artifacts/."""

    ALGORITMA_MLP = "mlp"
    ALGORITMA_DT = "dt"
    ALGORITMA_CHOICES = [
        (ALGORITMA_MLP, "MLP (Backpropagation)"),
        (ALGORITMA_DT, "Decision Tree"),
    ]

    algoritma = models.CharField(max_length=20, choices=ALGORITMA_CHOICES)
    rasio_uji = models.DecimalField(max_digits=3, decimal_places=2, validators=PROPORSI, help_text="0.30 atau 0.20")
    random_state = models.IntegerField()
    akurasi = models.DecimalField(max_digits=5, decimal_places=4, validators=PROPORSI)
    path_file = models.CharField(max_length=255)
    aktif = models.BooleanField(default=False, help_text="Model yang dipakai mode pengguna. Hanya satu yang aktif.")
    dilatih_pada = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "model_prediksi"
        ordering = ["-dilatih_pada"]
        verbose_name = "model prediksi"
        verbose_name_plural = "model prediksi"

    def __str__(self):
        persen = int(round((1 - self.rasio_uji) * 100))
        return f"{self.get_algoritma_display()} {persen}:{100 - persen} (rs={self.random_state})"

    def jadikan_aktif(self):
        """Aktifkan model ini dan nonaktifkan yang lain.

        MySQL tidak mendukung unique constraint bersyarat, jadi aturan "hanya satu aktif" dijaga di sini.
        """
        with transaction.atomic():
            ModelPrediksi.objects.exclude(pk=self.pk).filter(aktif=True).update(aktif=False)
            self.aktif = True
            self.save(update_fields=["aktif"])


class MetrikKelas(models.Model):
    """Precision, recall, F1, dan support satu kelas (label) pada satu model."""

    model = models.ForeignKey(ModelPrediksi, on_delete=models.CASCADE, related_name="metrik")
    label = models.ForeignKey(LabelKelayakan, on_delete=models.PROTECT, related_name="metrik")
    precision = models.DecimalField(max_digits=5, decimal_places=4, validators=PROPORSI)
    recall = models.DecimalField(max_digits=5, decimal_places=4, validators=PROPORSI)
    f1 = models.DecimalField(max_digits=5, decimal_places=4, validators=PROPORSI)
    support = models.PositiveIntegerField()

    class Meta:
        db_table = "metrik_kelas"
        ordering = ["model", "label__urutan"]
        verbose_name = "metrik kelas"
        verbose_name_plural = "metrik kelas"
        constraints = [
            models.UniqueConstraint(fields=["model", "label"], name="uq_metrik_model_label"),
        ]

    def __str__(self):
        return f"{self.model} - {self.label.nama}"
