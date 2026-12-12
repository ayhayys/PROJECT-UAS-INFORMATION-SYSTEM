"""
Daftar menu sidebar dashboard, terpusat di satu tempat.

Item tampil jika (1) peran user cocok dan (2) nama URL-nya sudah ada.
Jadi modul baru cukup membuat URL dengan nama di bawah ini, menu akan muncul sendiri.

Nama URL yang dipakai sesi berikutnya:
    kriteria:daftar          (sesi 04, Reski)
    penilaian:alternatif     (sesi 05, Irfan)
    penilaian:hasil          (sesi 07, Irfan)
    prediksi:model           (sesi 08, Zaky)
    laporan:index            (sesi 11, Reski)
"""
from dataclasses import dataclass

from django.urls import NoReverseMatch, reverse

from .peran import ADMIN, PENILAI, PIMPINAN, punya_peran


@dataclass(frozen=True)
class ItemMenu:
    label: str
    url_name: str
    peran: tuple
    aktif_jika: str  # prefix nama view (namespace:nama) yang membuat menu ini disorot


MENU = [
    ItemMenu("Dashboard", "dashboard", (ADMIN, PENILAI, PIMPINAN), "dashboard"),
    ItemMenu("Kriteria & Bobot", "kriteria:daftar", (ADMIN,), "kriteria:"),
    ItemMenu("Data Keluarga", "penilaian:alternatif", (ADMIN, PENILAI), "penilaian:alternatif"),
    ItemMenu("Hasil & Peringkat", "penilaian:hasil", (ADMIN, PIMPINAN), "penilaian:hasil"),
    ItemMenu("Model Prediksi", "prediksi:model", (ADMIN,), "prediksi:model"),
    ItemMenu("Laporan", "laporan:index", (ADMIN, PIMPINAN), "laporan:"),
    ItemMenu("Pengguna", "accounts:pengguna_daftar", (ADMIN,), "accounts:pengguna"),
]


def menu_untuk(request):
    """List dict {label, url, aktif} untuk user yang sedang login."""
    view_sekarang = request.resolver_match.view_name if request.resolver_match else ""
    hasil = []
    for item in MENU:
        if not punya_peran(request.user, *item.peran):
            continue
        try:
            url = reverse(item.url_name)
        except NoReverseMatch:
            continue  # halaman modul belum dibuat
        hasil.append({"label": item.label, "url": url, "aktif": view_sekarang.startswith(item.aktif_jika)})
    return hasil
