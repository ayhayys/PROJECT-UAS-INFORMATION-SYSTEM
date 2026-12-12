"""
Rumus Weighted Product (WP). Fungsi murni: input angka, output angka, tanpa database.

Untuk kriteria j dan alternatif i dengan nilai skala x_ij:
    1. Normalisasi bobot   w_j = bobot_j / sum(bobot)
    2. Pangkat             +w_j untuk benefit, -w_j untuk cost
    3. Vektor S            S_i = prod_j x_ij ** pangkat_j
    4. Vektor V            V_i = S_i / sum(S)
    5. Peringkat           urut V menurun (nilai V sama mendapat peringkat sama)
    6. Skor relatif        R_i = (S_i - S_min) / (S_max - S_min)
       S_min dan S_max dihitung dari rentang skala (bukan dari data), sehingga R tidak berubah
       hanya karena keluarga lain ditambah atau dihapus:
         S_min: benefit memakai nilai skala terkecil, cost memakai nilai skala terbesar
         S_max: kebalikannya
    7. Label               dari ambang R (lihat label_untuk)
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class HasilWP:
    bobot_normal: list
    pangkat: list
    s: list
    v: list
    r: list
    peringkat: list
    s_min: float
    s_max: float


def normalisasi_bobot(bobot):
    total = sum(bobot)
    if total <= 0 or any(b < 0 for b in bobot):
        raise ValueError("Bobot harus positif dan jumlahnya lebih dari 0.")
    return [b / total for b in bobot]


def hitung_pangkat(bobot_normal, is_cost):
    return [-w if cost else w for w, cost in zip(bobot_normal, is_cost)]


def vektor_s(nilai_baris, pangkat):
    if any(x <= 0 for x in nilai_baris):
        raise ValueError("Nilai skala harus lebih dari 0 (perpangkatan WP).")
    return math.prod(x ** p for x, p in zip(nilai_baris, pangkat))


def batas_s(pangkat, is_cost, skala_min, skala_max):
    """(S_min, S_max) dari rentang skala tiap kriteria."""
    terburuk = [smax if cost else smin for cost, smin, smax in zip(is_cost, skala_min, skala_max)]
    terbaik = [smin if cost else smax for cost, smin, smax in zip(is_cost, skala_min, skala_max)]
    return vektor_s(terburuk, pangkat), vektor_s(terbaik, pangkat)


def skor_relatif(s, s_min, s_max):
    if s_max <= s_min:
        return 0.0
    return min(max((s - s_min) / (s_max - s_min), 0.0), 1.0)


def peringkat(nilai_v):
    """Peringkat 1 = V terbesar. Nilai V yang sama mendapat peringkat sama (1, 2, 2, 4)."""
    urut = sorted(nilai_v, reverse=True)
    return [urut.index(v) + 1 for v in nilai_v]


def hitung_wp(nilai, bobot, is_cost, skala_min, skala_max):
    """
    nilai     : list baris per alternatif, tiap baris berisi nilai skala per kriteria (urutan kriteria sama)
    bobot     : bobot asli per kriteria (tidak harus berjumlah 100)
    is_cost   : True untuk kriteria cost
    skala_min : nilai skala terkecil per kriteria
    skala_max : nilai skala terbesar per kriteria
    """
    jumlah_kriteria = len(bobot)
    if not (len(is_cost) == len(skala_min) == len(skala_max) == jumlah_kriteria):
        raise ValueError("Panjang bobot, tipe, dan rentang skala harus sama dengan jumlah kriteria.")
    if any(len(baris) != jumlah_kriteria for baris in nilai):
        raise ValueError("Setiap alternatif harus punya nilai untuk semua kriteria.")

    w = normalisasi_bobot(bobot)
    p = hitung_pangkat(w, is_cost)
    s = [vektor_s(baris, p) for baris in nilai]
    total_s = sum(s)
    v = [si / total_s for si in s] if total_s else [0.0] * len(s)
    s_min, s_max = batas_s(p, is_cost, skala_min, skala_max)
    return HasilWP(
        bobot_normal=w,
        pangkat=p,
        s=s,
        v=v,
        r=[skor_relatif(si, s_min, s_max) for si in s],
        peringkat=peringkat(v),
        s_min=s_min,
        s_max=s_max,
    )


def label_untuk(r, ambang):
    """
    ambang: list (ambang_min, ambang_max, label). Batas bawah inklusif, batas atas eksklusif,
    kecuali batas atas 1 yang inklusif. Kembalikan label, atau None jika tidak ada yang cocok.
    """
    for minimum, maksimum, label in ambang:
        if minimum <= r < maksimum or (r == maksimum == 1):
            return label
    return None
