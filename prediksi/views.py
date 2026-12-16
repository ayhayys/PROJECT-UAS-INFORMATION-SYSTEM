from django.contrib import messages
from django.db.models import Avg
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.peran import ADMIN, peran_diperlukan
from kriteria.models import Kriteria, LabelKelayakan, SkalaKriteria
from penilaian import layanan as layanan_wp
from penilaian.models import Alternatif, HasilWP

from . import layanan_prediksi, pelatihan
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
    akurasi_tertinggi = max((m.akurasi for m in models), default=None)
    # Kalau ada beberapa model dengan akurasi tertinggi yang sama, tandai yang paling baru saja
    terbaik = next((m.pk for m in models if m.akurasi == akurasi_tertinggi), None)
    aktif = next((m for m in models if m.aktif), None)
    return render(request, "prediksi/daftar.html", {
        "models": models, "terbaik": terbaik, "kombinasi": KOMBINASI,
        "aktif": aktif, "peringatan": layanan_prediksi.peringatan_model(aktif),
        "jumlah_tidak_aktif": sum(1 for m in models if not m.aktif),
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
        return "bg-brand-400 text-brand-950"  # sage: teks gelap, bukan putih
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


@require_POST
@peran_diperlukan(ADMIN)
def hapus_tidak_aktif(request):
    """Rapikan daftar: hapus semua model yang tidak aktif beserta filenya."""
    lama = list(ModelPrediksi.objects.filter(aktif=False))
    for model in lama:
        pelatihan.hapus_model(model)
    messages.success(request, f"{len(lama)} model tidak aktif dihapus.")
    return redirect("prediksi:model")


# --- Validasi terhadap keputusan manual narasumber ----------------------------------------
MINIMAL_VALIDASI = 10  # ketentuan tugas: minimal 10 data


def _persen(bagian, total):
    return round(bagian * 100 / total, 1) if total else None


@peran_diperlukan(ADMIN)
def validasi(request):
    models = list(ModelPrediksi.objects.order_by("-aktif", "-dilatih_pada"))
    dipilih = next((m for m in models if str(m.pk) == request.GET.get("model")), None)
    try:
        model, berkas = layanan_prediksi.muat_model(dipilih)
    except layanan_prediksi.ModelTidakSiap as error:
        model, berkas, pesan_model = dipilih, None, str(error)
    else:
        pesan_model = None

    try:
        data = layanan_wp.siapkan_data()
    except layanan_wp.PerhitunganGagal:
        data = None
    baris = []
    if data:
        dengan_narasumber = [(a, n) for a, n in zip(data.alternatif, data.nilai) if a.label_narasumber_id]
        label_wp = dict(HasilWP.objects.values_list("alternatif_id", "label_id"))
        semua_label = LabelKelayakan.objects.in_bulk()
        prediksi = layanan_prediksi.prediksi_banyak(berkas, [n for _, n in dengan_narasumber]) if berkas else []
        for i, (alt, _) in enumerate(dengan_narasumber):
            wp = semua_label.get(label_wp.get(alt.pk))
            pred = prediksi[i] if prediksi else None
            baris.append({
                "alternatif": alt,
                "narasumber": semua_label.get(alt.label_narasumber_id),
                "wp": wp,
                "prediksi": pred,
                "cocok_wp": wp is not None and wp.pk == alt.label_narasumber_id,
                "cocok_model": pred is not None and pred.pk == alt.label_narasumber_id,
            })

    total = len(baris)
    cocok_wp = sum(b["cocok_wp"] for b in baris)
    cocok_model = sum(b["cocok_model"] for b in baris)
    belum_lengkap = Alternatif.objects.filter(label_narasumber__isnull=False).count() - total
    return render(request, "prediksi/validasi.html", {
        "models": models, "model": model, "pesan_model": pesan_model,
        "baris": baris, "total": total, "minimal": MINIMAL_VALIDASI,
        "cocok_wp": cocok_wp, "persen_wp": _persen(cocok_wp, total),
        "cocok_model": cocok_model, "persen_model": _persen(cocok_model, total) if berkas else None,
        "belum_lengkap": belum_lengkap,
    })


# --- Mode pengguna (publik, tanpa login, tanpa bobot) --------------------------------------


def cek(request):
    """Pengguna umum memilih kondisi tiap kriteria lalu mendapat label prediksi dari model aktif."""
    kriteria = list(Kriteria.objects.aktif().prefetch_related("skala"))
    try:
        _, berkas = layanan_prediksi.muat_model()
    except layanan_prediksi.ModelTidakSiap:
        berkas = None

    terpilih, hasil, kurang, jawaban = {}, None, [], []
    if request.method == "POST" and berkas:
        nilai = []
        for k in kriteria:
            skala = SkalaKriteria.objects.filter(pk=request.POST.get(f"kriteria_{k.pk}") or 0, kriteria=k).first()
            if skala is None:
                kurang.append(k.nama)
            else:
                terpilih[k.pk] = skala.pk
                nilai.append(skala.nilai)
                jawaban.append({"kriteria": k.nama, "keterangan": skala.keterangan})
        if not kurang:
            hasil = layanan_prediksi.prediksi_satu(berkas, nilai)
    return render(request, "prediksi/cek.html", {
        "kriteria": kriteria, "siap": berkas is not None, "hasil": hasil, "kurang": kurang,
        "jawaban": jawaban if hasil else [],
        "skala_terpilih": set(terpilih.values()),
    })
