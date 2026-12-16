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
def hitung_dan_simpan(oleh=None):
    """Hitung ulang WP untuk semua keluarga yang dinilai lengkap dan ganti seluruh isi hasil_wp.

    oleh: user yang menjalankan perhitungan (dicatat untuk jejak).
    """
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
            peringkat=hasil.peringkat[i], label=label, dihitung_pada=waktu, dihitung_oleh=oleh,
        ))
    HasilWP.objects.all().delete()
    HasilWP.objects.bulk_create(baris)
    return {"jumlah": len(baris), "belum_lengkap": len(data.belum_lengkap), "waktu": waktu}


def hasil_kedaluwarsa():
    """
    True jika snapshot hasil_wp berbeda dari perhitungan WP dengan data saat ini
    (bobot, skala, ambang, atau penilaian berubah tapi WP belum dihitung ulang).
    False jika belum ada hasil sama sekali.
    """
    tersimpan = {h.alternatif_id: h for h in HasilWP.objects.all()}
    if not tersimpan:
        return False
    try:
        data, sekarang = hitung()
        ambang = ambang_label()
    except PerhitunganGagal:
        return True
    if set(tersimpan) != {a.pk for a in data.alternatif}:
        return True
    for i, alternatif in enumerate(data.alternatif):
        h = tersimpan[alternatif.pk]
        label = wp.label_untuk(sekarang.r[i], ambang)
        if (h.peringkat != sekarang.peringkat[i] or abs(h.nilai_r - sekarang.r[i]) > 1e-9
                or h.label_id != getattr(label, "pk", None)):
            return True
    return False


def rincian(alternatif):
    """Perhitungan WP langkah demi langkah untuk satu keluarga, dihitung dari data saat ini."""
    data, hasil = hitung()
    try:
        i = data.alternatif.index(alternatif)
    except ValueError:
        raise PerhitunganGagal("Keluarga ini belum dinilai lengkap sehingga belum bisa dihitung.") from None
    keterangan = {p.kriteria_id: p.skala.keterangan for p in alternatif.penilaian.select_related("skala")}
    baris = []
    for j, k in enumerate(data.kriteria):
        x = data.nilai[i][j]
        baris.append({
            "kriteria": k, "nilai": x, "keterangan": keterangan.get(k.pk, ""),
            "bobot": k.bobot, "bobot_normal": hasil.bobot_normal[j], "pangkat": hasil.pangkat[j],
            "hasil_pangkat": x ** hasil.pangkat[j],
        })
    return {
        "baris": baris,
        "s": hasil.s[i], "total_s": sum(hasil.s), "v": hasil.v[i],
        "s_min": hasil.s_min, "s_max": hasil.s_max, "r": hasil.r[i],
        "peringkat": hasil.peringkat[i], "jumlah_alternatif": len(data.alternatif),
        "label": wp.label_untuk(hasil.r[i], ambang_label()),
    }


def sebaran_dengan_ambang(batas_bawah, nilai_r):
    """
    Pratinjau: berapa keluarga per label jika batas bawah label diubah.
    batas_bawah: list (label, ambang_min) urut naik; label terakhir berakhir di 1.
    """
    hasil = []
    for idx, (label, minimum) in enumerate(batas_bawah):
        maksimum = batas_bawah[idx + 1][1] if idx + 1 < len(batas_bawah) else 1.0
        jumlah = sum(1 for r in nilai_r if minimum <= r < maksimum or (r == maksimum == 1.0))
        hasil.append({"label": label, "min": minimum, "max": maksimum, "jumlah": jumlah,
                      "persen": round(jumlah * 100 / len(nilai_r)) if nilai_r else 0})
    return hasil
