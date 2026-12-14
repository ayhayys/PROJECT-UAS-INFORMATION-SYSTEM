from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from kriteria.models import Kriteria, LabelKelayakan, SkalaKriteria


class WilayahRT(models.Model):
    nomor_rt = models.CharField(max_length=5, help_text="Contoh: 01")
    nomor_rw = models.CharField(max_length=5, blank=True, help_text="Contoh: 03")
    kelurahan = models.CharField(max_length=100, blank=True)

    class Meta:
        db_table = "wilayah_rt"
        ordering = ["nomor_rw", "nomor_rt"]
        verbose_name = "wilayah RT"
        verbose_name_plural = "wilayah RT"
        constraints = [
            models.UniqueConstraint(fields=["nomor_rt", "nomor_rw", "kelurahan"], name="uq_wilayah_rt"),
        ]

    def __str__(self):
        teks = f"RT {self.nomor_rt}"
        if self.nomor_rw:
            teks += f" / RW {self.nomor_rw}"
        return teks


class Alternatif(models.Model):
    """Keluarga yang dinilai. Kode wajib; nama kepala keluarga opsional (hanya dengan izin warga). Tanpa NIK."""

    kode = models.CharField(max_length=20, unique=True, help_text="Kode atau inisial, mis. K001.")
    nama = models.CharField(
        max_length=100, blank=True,
        help_text="Opsional. Nama kepala keluarga, hanya jika warga mengizinkan. Jangan isi NIK atau alamat.",
    )
    wilayah_rt = models.ForeignKey(WilayahRT, on_delete=models.PROTECT, related_name="alternatif")
    label_narasumber = models.ForeignKey(
        LabelKelayakan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Keputusan manual narasumber (untuk validasi model). Boleh kosong.",
    )
    dibuat_pada = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "alternatif"
        ordering = ["kode"]
        verbose_name = "alternatif"
        verbose_name_plural = "alternatif"

    def __str__(self):
        return f"{self.kode} · {self.nama}" if self.nama else self.kode


class Penilaian(models.Model):
    """Nilai satu alternatif pada satu kriteria, berupa pilihan dari skala kriteria tersebut."""

    alternatif = models.ForeignKey(Alternatif, on_delete=models.CASCADE, related_name="penilaian")
    kriteria = models.ForeignKey(Kriteria, on_delete=models.CASCADE, related_name="penilaian")
    skala = models.ForeignKey(SkalaKriteria, on_delete=models.PROTECT, related_name="penilaian")
    penilai = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="penilaian"
    )
    dinilai_pada = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "penilaian"
        ordering = ["alternatif__kode", "kriteria__urutan"]
        verbose_name = "penilaian"
        verbose_name_plural = "penilaian"
        constraints = [
            models.UniqueConstraint(fields=["alternatif", "kriteria"], name="uq_penilaian_alternatif_kriteria"),
        ]

    def __str__(self):
        return f"{self.alternatif.kode} - {self.kriteria.kode} = {self.skala.nilai}"

    def clean(self):
        # kriteria_id disimpan dua kali (langsung dan lewat skala), jadi wajib konsisten
        if self.skala_id and self.kriteria_id and self.skala.kriteria_id != self.kriteria_id:
            raise ValidationError({"skala": "Skala yang dipilih bukan milik kriteria ini."})


class HasilWP(models.Model):
    """Snapshot hasil perhitungan WP terakhir. Dihitung ulang setiap bobot, skala, ambang, atau penilaian berubah."""

    alternatif = models.OneToOneField(Alternatif, on_delete=models.CASCADE, related_name="hasil_wp")
    nilai_s = models.FloatField()
    nilai_v = models.FloatField()
    nilai_r = models.FloatField()
    peringkat = models.PositiveIntegerField()
    label = models.ForeignKey(LabelKelayakan, on_delete=models.PROTECT, related_name="hasil_wp")
    dihitung_pada = models.DateTimeField()
    dihitung_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "hasil_wp"
        ordering = ["peringkat"]
        verbose_name = "hasil WP"
        verbose_name_plural = "hasil WP"

    def __str__(self):
        return f"#{self.peringkat} {self.alternatif.kode} ({self.label.nama})"
