"""Dashboard per peran: ringkasan angka (hanya membaca data dari app lain) dan view-nya."""
from django.db.models import Count, Q
from django.shortcuts import render

from kriteria.models import Kriteria, LabelKelayakan
from penilaian.models import Alternatif, HasilWP
from prediksi.models import ModelPrediksi

from .peran import ADMIN, PENILAI, PIMPINAN, peran_diperlukan, peran_user


def _alternatif_dengan_jumlah_nilai():
    return Alternatif.objects.select_related("wilayah_rt").annotate(
        jumlah_nilai=Count("penilaian", filter=Q(penilaian__kriteria__aktif=True))
    )


def progres_penilaian():
    """Berapa keluarga sudah dinilai lengkap (semua kriteria aktif) dan daftar yang belum."""
    jumlah_kriteria = Kriteria.objects.aktif().count()
    semua = _alternatif_dengan_jumlah_nilai()
    total = semua.count()
    if jumlah_kriteria:
        sudah = semua.filter(jumlah_nilai__gte=jumlah_kriteria).count()
        belum = semua.filter(jumlah_nilai__lt=jumlah_kriteria).order_by("kode")
    else:
        sudah, belum = 0, semua.order_by("kode")
    return {
        "total": total,
        "sudah": sudah,
        "persen": round(sudah * 100 / total) if total else 0,
        "jumlah_kriteria": jumlah_kriteria,
        "belum_dinilai": list(belum[:10]),
        "sisa_belum": max(total - sudah - 10, 0),
    }


def sebaran_label():
    """Jumlah keluarga per label dari hasil WP terakhir, beserta persentasenya."""
    labels = LabelKelayakan.objects.annotate(jumlah=Count("hasil_wp")).order_by("urutan")
    total = sum(label.jumlah for label in labels)
    return {
        "total": total,
        "baris": [
            {"label": label, "jumlah": label.jumlah, "persen": round(label.jumlah * 100 / total) if total else 0}
            for label in labels
        ],
    }


def peringkat_teratas(n=10):
    return list(HasilWP.objects.select_related("alternatif", "label").order_by("peringkat")[:n])


def model_aktif():
    return ModelPrediksi.objects.filter(aktif=True).first()


@peran_diperlukan(ADMIN, PENILAI, PIMPINAN)
def dashboard(request):
    """Satu halaman dashboard; bagian yang tampil menyesuaikan peran user."""
    milik = peran_user(request.user)
    adalah_admin = ADMIN in milik
    konteks = {
        "nama_peran": ", ".join(sorted(milik)),
        "tampil_progres": adalah_admin or PENILAI in milik,
        "tampil_hasil": adalah_admin or PIMPINAN in milik,
        "tampil_admin": adalah_admin,
    }
    if konteks["tampil_progres"]:
        konteks["progres"] = progres_penilaian()
    if konteks["tampil_hasil"]:
        konteks["sebaran"] = sebaran_label()
        konteks["teratas"] = peringkat_teratas()
    if adalah_admin:
        konteks["model_aktif"] = model_aktif()
    return render(request, "accounts/dashboard.html", konteks)
