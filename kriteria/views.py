from django.contrib import messages
from django.db import transaction
from django.db.models import Count, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render

from accounts.peran import ADMIN, peran_diperlukan

from .forms import KriteriaForm, LabelFormSet, SkalaFormSet
from .models import Kriteria, LabelKelayakan

PESAN_HITUNG_ULANG = "Kriteria berubah. Hitung ulang WP dan latih ulang model agar hasil sesuai."


def kriteria_dengan_bobot_normal():
    """Semua kriteria, dengan atribut bobot_normal (0-1) untuk yang aktif; None untuk yang nonaktif."""
    semua = list(Kriteria.objects.annotate(jumlah_skala=Count("skala")).order_by("urutan", "kode"))
    total = sum(k.bobot for k in semua if k.aktif)
    for k in semua:
        k.bobot_normal = float(k.bobot / total) if (k.aktif and total) else None
        k.persen = round(k.bobot_normal * 100, 1) if k.bobot_normal is not None else None
    return semua, total


@peran_diperlukan(ADMIN)
def daftar(request):
    semua, total = kriteria_dengan_bobot_normal()
    return render(request, "kriteria/daftar.html", {
        "kriteria": semua,
        "total_bobot": total,
        "jumlah_aktif": sum(1 for k in semua if k.aktif),
        "tanpa_skala": [k for k in semua if k.aktif and not k.jumlah_skala],
    })


@peran_diperlukan(ADMIN)
def tambah(request):
    form = KriteriaForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        kriteria = form.save()
        messages.success(request, f"Kriteria {kriteria.kode} ditambahkan.")
        messages.warning(request, PESAN_HITUNG_ULANG)
        return redirect("kriteria:daftar")
    return render(request, "kriteria/form.html", {"form": form, "judul": "Tambah kriteria"})


@peran_diperlukan(ADMIN)
def ubah(request, pk):
    kriteria = get_object_or_404(Kriteria, pk=pk)
    form = KriteriaForm(request.POST or None, request.FILES or None, instance=kriteria)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Kriteria {kriteria.kode} disimpan.")
        messages.warning(request, PESAN_HITUNG_ULANG)
        return redirect("kriteria:daftar")
    return render(request, "kriteria/form.html", {"form": form, "judul": f"Ubah kriteria {kriteria.kode}", "kriteria": kriteria})


@peran_diperlukan(ADMIN)
def hapus(request, pk):
    kriteria = get_object_or_404(Kriteria, pk=pk)
    dipakai = kriteria.penilaian.count()
    if request.method == "POST":
        if dipakai:
            # Penilaian memakai on_delete=CASCADE: menghapus kriteria ikut menghapus penilaiannya
            messages.error(request, f"Kriteria {kriteria.kode} sudah dipakai di {dipakai} penilaian. Nonaktifkan saja, jangan dihapus.")
            return redirect("kriteria:daftar")
        kode = kriteria.kode
        if kriteria.gambar:
            kriteria.gambar.delete(save=False)
        kriteria.delete()
        messages.success(request, f"Kriteria {kode} dihapus.")
        messages.warning(request, PESAN_HITUNG_ULANG)
        return redirect("kriteria:daftar")
    return render(request, "kriteria/hapus.html", {"kriteria": kriteria, "dipakai": dipakai})


@peran_diperlukan(ADMIN)
def skala(request, pk):
    kriteria = get_object_or_404(Kriteria, pk=pk)
    formset = SkalaFormSet(request.POST or None, instance=kriteria, prefix="skala")
    if request.method == "POST" and formset.is_valid():
        try:
            with transaction.atomic():
                formset.save()
        except ProtectedError:
            # Penjaga terakhir jika skala dipakai penilaian di antara validasi dan penyimpanan
            messages.error(request, "Ada skala yang sudah dipakai penilaian sehingga tidak bisa dihapus.")
        else:
            messages.success(request, f"Skala {kriteria.kode} disimpan.")
            messages.warning(request, PESAN_HITUNG_ULANG)
            return redirect("kriteria:skala", pk=kriteria.pk)
    return render(request, "kriteria/skala.html", {"kriteria": kriteria, "formset": formset})


@peran_diperlukan(ADMIN)
def label(request):
    formset = LabelFormSet(request.POST or None, queryset=LabelKelayakan.objects.order_by("ambang_min_r"), prefix="label")
    if request.method == "POST" and formset.is_valid():
        formset.save()
        messages.success(request, "Ambang label disimpan.")
        messages.warning(request, "Ambang label berubah. Hitung ulang WP dan latih ulang model agar hasil sesuai.")
        return redirect("kriteria:label")
    labels = list(LabelKelayakan.objects.order_by("ambang_min_r"))
    for lbl in labels:
        lbl.lebar = float((lbl.ambang_max_r - lbl.ambang_min_r) * 100)
    return render(request, "kriteria/label.html", {"formset": formset, "labels": labels})
