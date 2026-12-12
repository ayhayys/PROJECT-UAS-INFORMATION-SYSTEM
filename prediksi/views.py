from django.contrib import messages
from django.db.models import Avg
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.peran import ADMIN, peran_diperlukan
from kriteria.models import LabelKelayakan

from . import pelatihan
from .models import ModelPrediksi

KOMBINASI = {
    "semua": "Semua (MLP & Decision Tree, 70:30 & 80:20)",
    "mlp-0.30": "MLP, 70:30",
    "mlp-0.20": "MLP, 80:20",
    "dt-0.30": "Decision Tree, 70:30",
    "dt-0.20": "Decision Tree, 80:20",
}


@peran_diperlukan(ADMIN)
def daftar(request):
    models = list(ModelPrediksi.objects.annotate(macro_f1=Avg("metrik__f1")).order_by("-dilatih_pada"))
    terbaik = max((m.akurasi for m in models), default=None)
    return render(request, "prediksi/daftar.html", {
        "models": models, "terbaik": terbaik, "kombinasi": KOMBINASI,
        "random_state": request.GET.get("random_state", "42"),
    })


@require_POST
@peran_diperlukan(ADMIN)
def latih(request):
    try:
        random_state = int(request.POST.get("random_state", ""))
    except ValueError:
        messages.error(request, "random_state harus bilangan bulat.")
        return redirect("prediksi:model")
    pilihan = request.POST.get("kombinasi", "semua")
    try:
        if pilihan == "semua":
            hasil = pelatihan.latih_semua(random_state)
        elif pilihan in KOMBINASI:
            algoritma, rasio = pilihan.split("-")
            hasil = [pelatihan.latih(algoritma, rasio, random_state)]
        else:
            messages.error(request, "Kombinasi tidak dikenal.")
            return redirect("prediksi:model")
    except pelatihan.PelatihanGagal as error:
        messages.error(request, f"Model belum bisa dilatih: {error}")
    else:
        messages.success(request, f"{len(hasil)} model dilatih dengan random_state {random_state}.")
    return redirect("prediksi:model")


def _warna_sel(nilai, total_baris):
    """Kelas warna heatmap berdasarkan proporsi sel terhadap jumlah baris (kelas aktual)."""
    if not nilai or not total_baris:
        return "bg-white text-slate-400"
    rasio = nilai / total_baris
    if rasio < 0.25:
        return "bg-brand-100 text-brand-900"
    if rasio < 0.5:
        return "bg-brand-200 text-brand-900"
    if rasio < 0.75:
        return "bg-brand-400 text-white"
    return "bg-brand-700 text-white"


@peran_diperlukan(ADMIN)
def detail(request, pk):
    model = get_object_or_404(ModelPrediksi, pk=pk)
    metrik = list(model.metrik.select_related("label").order_by("label__urutan"))
    berkas = pelatihan.muat_berkas(model)
    matriks, salah = None, []
    if berkas:
        label = {lbl.pk: lbl for lbl in LabelKelayakan.objects.filter(pk__in=berkas["id_label"])}
        urutan = [label.get(i) for i in berkas["id_label"]]
        matriks = []
        for i, (lbl, baris) in enumerate(zip(urutan, berkas["confusion_matrix"])):
            total = sum(baris)
            matriks.append({
                "label": lbl,
                "sel": [{"nilai": n, "kelas": _warna_sel(n, total), "diagonal": i == j} for j, n in enumerate(baris)],
            })
        salah = [{"kode": s["kode"], "aktual": label.get(s["aktual"]), "prediksi": label.get(s["prediksi"])}
                 for s in berkas["salah_prediksi"]]
        kolom = urutan
    else:
        kolom = []
    return render(request, "prediksi/detail.html", {
        "model": model, "metrik": metrik, "berkas": berkas, "matriks": matriks, "kolom": kolom, "salah": salah,
        "macro_f1": sum(m.f1 for m in metrik) / len(metrik) if metrik else None,
    })


@require_POST
@peran_diperlukan(ADMIN)
def aktifkan(request, pk):
    model = get_object_or_404(ModelPrediksi, pk=pk)
    if pelatihan.muat_berkas(model) is None:
        messages.error(request, "File model tidak ditemukan. Latih ulang model ini.")
    else:
        model.jadikan_aktif()
        messages.success(request, f"{model} sekarang dipakai untuk mode pengguna.")
    return redirect("prediksi:model")


@require_POST
@peran_diperlukan(ADMIN)
def hapus(request, pk):
    model = get_object_or_404(ModelPrediksi, pk=pk)
    nama = str(model)
    pelatihan.hapus_model(model)
    messages.success(request, f"Model {nama} dihapus.")
    return redirect("prediksi:model")
