"""
Memakai model tersimpan untuk memprediksi label: dipakai mode pengguna (publik) dan validasi narasumber.

Model hanya boleh dipakai jika daftar kriteria saat training sama persis dengan kriteria aktif sekarang
(kode dan urutannya). Jika kriteria berubah, Admin harus melatih ulang (AGENTS.md bagian 4.4).
"""
from django.db.models import Max

from kriteria.models import Kriteria, LabelKelayakan
from penilaian import layanan as layanan_wp
from penilaian.models import HasilWP

from . import pelatihan
from .models import ModelPrediksi


class ModelTidakSiap(Exception):
    pass


def muat_model(model=None):
    """Kembalikan (ModelPrediksi, berkas). Default: model aktif."""
    model = model or ModelPrediksi.objects.filter(aktif=True).first()
    if model is None:
        raise ModelTidakSiap("Belum ada model aktif. Admin perlu melatih model terlebih dahulu.")
    berkas = pelatihan.muat_berkas(model)
    if berkas is None:
        raise ModelTidakSiap("File model tidak ditemukan. Admin perlu melatih ulang model.")
    kriteria_sekarang = list(Kriteria.objects.aktif().values_list("kode", flat=True))
    if berkas["kode_kriteria"] != kriteria_sekarang:
        raise ModelTidakSiap("Kriteria sudah berubah sejak model dilatih. Admin perlu melatih ulang model.")
    return model, berkas


def peringatan_model(model):
    """
    Alasan model perlu dilatih ulang karena data sudah berubah sejak training, atau None jika masih sesuai.
    Model tetap bisa dipakai; ini hanya peringatan untuk Admin.
    """
    if model is None:
        return None
    terakhir_wp = HasilWP.objects.aggregate(t=Max("dihitung_pada"))["t"]
    if terakhir_wp is None:
        return "Belum ada hasil WP untuk data keluarga saat ini, jadi model ini masih memakai pola dari data lama."
    if layanan_wp.hasil_kedaluwarsa():
        return "Data penilaian atau kriteria berubah setelah WP terakhir dihitung. Hitung ulang WP, lalu latih ulang model."
    if terakhir_wp > model.dilatih_pada:
        return "WP dihitung ulang setelah model ini dilatih. Latih ulang supaya model mengikuti hasil WP terbaru."
    return None


def prediksi_banyak(berkas, daftar_nilai):
    """daftar_nilai: list baris nilai skala (urut kriteria aktif). Kembalikan list LabelKelayakan."""
    if not daftar_nilai:
        return []
    id_label = berkas["estimator"].predict([[float(n) for n in baris] for baris in daftar_nilai])
    label = LabelKelayakan.objects.in_bulk(set(int(i) for i in id_label))
    return [label.get(int(i)) for i in id_label]


def prediksi_satu(berkas, nilai):
    return prediksi_banyak(berkas, [nilai])[0]
