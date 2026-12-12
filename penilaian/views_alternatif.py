from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.peran import ADMIN, PENILAI, peran_diperlukan
from kriteria.models import Kriteria

from .forms import AlternatifForm
from .models import Alternatif, WilayahRT


def alternatif_dengan_progres():
    """Alternatif beserta jumlah kriteria aktif yang sudah dinilai."""
    return Alternatif.objects.select_related("wilayah_rt", "label_narasumber", "hasil_wp__label").annotate(
        jumlah_nilai=Count("penilaian", filter=Q(penilaian__kriteria__aktif=True))
    )


@peran_diperlukan(ADMIN, PENILAI)
def daftar(request):
    jumlah_kriteria = Kriteria.objects.aktif().count()
    q = request.GET.get("q", "").strip()
    rt = request.GET.get("rt", "")
    status = request.GET.get("status", "")

    data = alternatif_dengan_progres().order_by("kode")
    if q:
        data = data.filter(kode__icontains=q)
    if rt:
        data = data.filter(wilayah_rt_id=rt)
    if status == "lengkap":
        data = data.filter(jumlah_nilai__gte=jumlah_kriteria)
    elif status == "belum":
        data = data.filter(jumlah_nilai__lt=jumlah_kriteria)

    return render(request, "penilaian/alternatif_daftar.html", {
        "alternatif": data,
        "jumlah_kriteria": jumlah_kriteria,
        "daftar_rt": WilayahRT.objects.all(),
        "q": q, "rt": rt, "status": status,
        "total": Alternatif.objects.count(),
    })


@peran_diperlukan(ADMIN, PENILAI)
def tambah(request):
    form = AlternatifForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        alternatif = form.save()
        messages.success(request, f"Keluarga {alternatif.kode} ditambahkan.")
        return redirect("penilaian:alternatif")
    return render(request, "penilaian/alternatif_form.html", {"form": form, "judul": "Tambah keluarga"})


@peran_diperlukan(ADMIN, PENILAI)
def ubah(request, pk):
    alternatif = get_object_or_404(Alternatif, pk=pk)
    form = AlternatifForm(request.POST or None, instance=alternatif)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Data keluarga {alternatif.kode} disimpan.")
        return redirect("penilaian:alternatif")
    return render(request, "penilaian/alternatif_form.html", {"form": form, "judul": f"Ubah keluarga {alternatif.kode}"})


@peran_diperlukan(ADMIN, PENILAI)
def hapus(request, pk):
    alternatif = get_object_or_404(Alternatif, pk=pk)
    if request.method == "POST":
        kode = alternatif.kode
        alternatif.delete()  # penilaian dan hasil WP ikut terhapus
        messages.success(request, f"Keluarga {kode} beserta penilaiannya dihapus.")
        messages.warning(request, "Data keluarga berubah. Hitung ulang WP agar peringkat sesuai.")
        return redirect("penilaian:alternatif")
    return render(request, "penilaian/alternatif_hapus.html", {
        "alternatif": alternatif,
        "jumlah_penilaian": alternatif.penilaian.count(),
    })
