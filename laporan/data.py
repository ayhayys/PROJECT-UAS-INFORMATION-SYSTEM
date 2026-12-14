"""
Pengumpul data laporan. Hanya membaca: hasil_wp (snapshot), kriteria aktif, penilaian, dan label.
Dipakai bersama oleh halaman laporan, ekspor Excel, dan ekspor PDF supaya isinya selalu sama.
"""
from dataclasses import dataclass, field
from datetime import datetime

from django.db.models import Max
from django.utils import timezone

from kriteria.models import Kriteria, LabelKelayakan
from penilaian import layanan, wp
from penilaian.models import Alternatif, HasilWP, Penilaian


@dataclass
class DataLaporan:
    kriteria: list  # dict: kode, nama, tipe, bobot, bobot_normal
    baris: list  # dict: peringkat, kode, wilayah, nilai (list per kriteria), s, v, r, label
    sebaran: list  # dict: label, ambang_min, ambang_max, jumlah, persen
    jumlah_keluarga: int
    belum_berperingkat: int
    dihitung_pada: datetime | None
    dibuat_pada: datetime = field(default_factory=timezone.now)
    perlu_hitung_ulang: bool = False

    @property
    def kosong(self):
        return not self.baris


def _perlu_hitung_ulang(hasil):
    """True jika snapshot hasil_wp berbeda dari perhitungan WP dengan data saat ini."""
    try:
        data, sekarang = layanan.hitung()
        ambang = layanan.ambang_label()
    except layanan.PerhitunganGagal:
        return True
    tersimpan = {h.alternatif_id: h for h in hasil}
    if set(tersimpan) != {a.pk for a in data.alternatif}:
        return True
    for i, alternatif in enumerate(data.alternatif):
        h = tersimpan[alternatif.pk]
        label = wp.label_untuk(sekarang.r[i], ambang)
        if h.peringkat != sekarang.peringkat[i] or abs(h.nilai_r - sekarang.r[i]) > 1e-9 or h.label_id != getattr(label, "pk", None):
            return True
    return False


def kumpulkan():
    kriteria = list(Kriteria.objects.aktif())
    total_bobot = sum(float(k.bobot) for k in kriteria)
    daftar_kriteria = [{
        "kode": k.kode, "nama": k.nama, "tipe": k.get_tipe_display(), "bobot": float(k.bobot),
        "bobot_normal": float(k.bobot) / total_bobot if total_bobot else 0.0,
    } for k in kriteria]

    hasil = list(HasilWP.objects.select_related("alternatif__wilayah_rt", "label").order_by("peringkat", "alternatif__kode"))
    nilai = {}
    for alternatif_id, kriteria_id, angka in Penilaian.objects.filter(
        alternatif__hasil_wp__isnull=False
    ).values_list("alternatif_id", "kriteria_id", "skala__nilai"):
        nilai[(alternatif_id, kriteria_id)] = angka

    baris = [{
        "peringkat": h.peringkat,
        "kode": h.alternatif.kode,
        "wilayah": str(h.alternatif.wilayah_rt),
        "nilai": [nilai.get((h.alternatif_id, k.pk)) for k in kriteria],
        "s": h.nilai_s, "v": h.nilai_v, "r": h.nilai_r,
        "label": h.label,
    } for h in hasil]

    jumlah = len(baris)
    sebaran = []
    for lbl in LabelKelayakan.objects.order_by("urutan"):
        n = sum(1 for b in baris if b["label"].pk == lbl.pk)
        sebaran.append({
            "label": lbl, "ambang_min": float(lbl.ambang_min_r), "ambang_max": float(lbl.ambang_max_r),
            "jumlah": n, "persen": round(n * 100 / jumlah) if jumlah else 0,
        })

    return DataLaporan(
        kriteria=daftar_kriteria,
        baris=baris,
        sebaran=sebaran,
        jumlah_keluarga=jumlah,
        belum_berperingkat=Alternatif.objects.count() - jumlah,
        dihitung_pada=HasilWP.objects.aggregate(t=Max("dihitung_pada"))["t"],
        perlu_hitung_ulang=bool(hasil) and _perlu_hitung_ulang(hasil),
    )
