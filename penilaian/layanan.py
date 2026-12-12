"""
Layanan perhitungan WP: ambil data dari database, hitung dengan fungsi murni di wp.py,
lalu simpan snapshot ke hasil_wp.
"""
from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from kriteria.models import Kriteria, LabelKelayakan

from . import wp
from .models import Alternatif, HasilWP


class PerhitunganGagal(Exception):
    pass


@dataclass
class DataPerhitungan:
    kriteria: list
    alternatif: list  # hanya yang dinilai lengkap
    nilai: list  # baris nilai skala per alternatif, urut kriteria
    belum_lengkap: list


def siapkan_data():
    kriteria = list(Kriteria.objects.aktif().prefetch_related("skala"))
    if not kriteria:
        raise PerhitunganGagal("Belum ada kriteria aktif.")
    tanpa_skala = [k.kode for k in kriteria if not k.skala.all()]
    if tanpa_skala:
        raise PerhitunganGagal(f"Kriteria belum punya skala: {', '.join(tanpa_skala)}.")

    lengkap, nilai, belum = [], [], []
    semua = Alternatif.objects.prefetch_related("penilaian__skala").order_by("kode")
    for alternatif in semua:
        per_kriteria = {p.kriteria_id: p.skala.nilai for p in alternatif.penilaian.all()}
        if all(k.pk in per_kriteria for k in kriteria):
            lengkap.append(alternatif)
            nilai.append([per_kriteria[k.pk] for k in kriteria])
        else:
            belum.append(alternatif)
    return DataPerhitungan(kriteria, lengkap, nilai, belum)


def _argumen_wp(data):
    nilai_skala = [[s.nilai for s in k.skala.all()] for k in data.kriteria]
    return {
        "nilai": data.nilai,
        "bobot": [float(k.bobot) for k in data.kriteria],
        "is_cost": [k.is_cost for k in data.kriteria],
        "skala_min": [min(n) for n in nilai_skala],
        "skala_max": [max(n) for n in nilai_skala],
    }


def ambang_label():
    labels = list(LabelKelayakan.objects.order_by("ambang_min_r"))
    if not labels:
        raise PerhitunganGagal("Belum ada label kelayakan.")
    return [(float(lbl.ambang_min_r), float(lbl.ambang_max_r), lbl) for lbl in labels]


def hitung(data=None):
    """Hitung WP tanpa menyimpan. Kembalikan (data, hasil wp)."""
    data = data or siapkan_data()
    if not data.alternatif:
        raise PerhitunganGagal("Belum ada keluarga yang dinilai lengkap.")
    return data, wp.hitung_wp(**_argumen_wp(data))


@transaction.atomic
def hitung_dan_simpan():
    """Hitung ulang WP untuk semua keluarga yang dinilai lengkap dan ganti seluruh isi hasil_wp."""
    data, hasil = hitung()
    ambang = ambang_label()
    waktu = timezone.now()
    baris = []
    for i, alternatif in enumerate(data.alternatif):
        label = wp.label_untuk(hasil.r[i], ambang)
        if label is None:
            raise PerhitunganGagal(f"Skor R {hasil.r[i]:.3f} tidak masuk ambang label mana pun. Periksa ambang label.")
        baris.append(HasilWP(
            alternatif=alternatif, nilai_s=hasil.s[i], nilai_v=hasil.v[i], nilai_r=hasil.r[i],
            peringkat=hasil.peringkat[i], label=label, dihitung_pada=waktu,
        ))
    HasilWP.objects.all().delete()
    HasilWP.objects.bulk_create(baris)
    return {"jumlah": len(baris), "belum_lengkap": len(data.belum_lengkap), "waktu": waktu}
