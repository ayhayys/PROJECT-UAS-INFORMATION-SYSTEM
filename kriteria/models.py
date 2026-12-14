from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models


class KriteriaQuerySet(models.QuerySet):
    def aktif(self):
        """Kriteria yang dipakai di perhitungan WP, form penilaian, dan model ML."""
        return self.filter(aktif=True).order_by("urutan", "kode")


class Kriteria(models.Model):
    TIPE_BENEFIT = "benefit"
    TIPE_COST = "cost"
    TIPE_CHOICES = [
        (TIPE_BENEFIT, "Benefit"),
        (TIPE_COST, "Cost"),
    ]

    kode = models.CharField(max_length=5, unique=True, help_text="Contoh: C1, C2, ...")
    nama = models.CharField(max_length=100)
    tipe = models.CharField(
        max_length=7,
        choices=TIPE_CHOICES,
        help_text="Benefit: nilai besar = makin layak. Cost: nilai besar = makin mampu (pangkat negatif di WP).",
    )
    bobot = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Bobot dari narasumber. Tidak harus berjumlah 100, dinormalisasi otomatis.",
    )
    urutan = models.PositiveSmallIntegerField(default=1, help_text="Urutan tampil dan urutan fitur model ML.")
    aktif = models.BooleanField(default=True)
    gambar = models.FileField(
        upload_to="kriteria/", blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
        help_text="Opsional. Foto latar kartu kriteria di beranda (JPG, PNG, atau WEBP, maksimal 2 MB).",
    )

    objects = KriteriaQuerySet.as_manager()

    class Meta:
        db_table = "kriteria"
        ordering = ["urutan", "kode"]
        verbose_name = "kriteria"
        verbose_name_plural = "kriteria"

    def __str__(self):
        return f"{self.kode} - {self.nama}"

    @property
    def is_cost(self):
        return self.tipe == self.TIPE_COST


class SkalaKriteria(models.Model):
    """Skala penilaian 1-5 per kriteria. Disimpan terpisah dari tabel penilaian."""

    kriteria = models.ForeignKey(Kriteria, on_delete=models.CASCADE, related_name="skala")
    nilai = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    keterangan = models.CharField(max_length=150)
    batas_bawah = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text="Untuk kriteria angka (mis. penghasilan). Inklusif.",
    )
    batas_atas = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text="Eksklusif. Kosongkan untuk rentang terbuka (mis. lebih dari Rp4 jt).",
    )

    class Meta:
        db_table = "skala_kriteria"
        ordering = ["kriteria__urutan", "nilai"]
        verbose_name = "skala kriteria"
        verbose_name_plural = "skala kriteria"
        constraints = [
            models.UniqueConstraint(fields=["kriteria", "nilai"], name="uq_skala_kriteria_nilai"),
        ]

    def __str__(self):
        return f"{self.kriteria.kode} = {self.nilai}: {self.keterangan}"

    def clean(self):
        if self.batas_bawah is not None and self.batas_atas is not None and self.batas_bawah >= self.batas_atas:
            raise ValidationError({"batas_atas": "Batas atas harus lebih besar dari batas bawah."})


class LabelKelayakan(models.Model):
    """Label hasil SPK berdasarkan skor relatif R (0 sampai 1). Ambang bisa diubah tanpa mengubah kode."""

    nama = models.CharField(max_length=30, unique=True)
    ambang_min_r = models.DecimalField(
        max_digits=4, decimal_places=3,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
        help_text="Batas bawah R (inklusif).",
    )
    ambang_max_r = models.DecimalField(
        max_digits=4, decimal_places=3,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
        help_text="Batas atas R (eksklusif, kecuali 1,000 yang inklusif).",
    )
    urutan = models.PositiveSmallIntegerField(default=1)

    class Meta:
        db_table = "label_kelayakan"
        ordering = ["urutan"]
        verbose_name = "label kelayakan"
        verbose_name_plural = "label kelayakan"

    def __str__(self):
        return self.nama

    def clean(self):
        if (
            self.ambang_min_r is not None
            and self.ambang_max_r is not None
            and self.ambang_min_r >= self.ambang_max_r
        ):
            raise ValidationError({"ambang_max_r": "Ambang atas harus lebih besar dari ambang bawah."})

    @property
    def badge_class(self):
        """Kelas CSS badge: label teratas (sampai R=1) hijau, terbawah (dari R=0) merah, sisanya amber."""
        if self.ambang_max_r >= 1:
            return "badge-layak"
        if self.ambang_min_r <= 0:
            return "badge-tidak-layak"
        return "badge-pertimbangan"
