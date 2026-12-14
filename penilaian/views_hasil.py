from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.peran import ADMIN, PIMPINAN, peran_diperlukan
from kriteria.models import LabelKelayakan

from . import layanan
from .models import Alternatif, HasilWP


@peran_diperlukan(ADMIN, PIMPINAN)
def hasil(request):
    label_dipilih = request.GET.get("label", "")
    q = request.GET.get("q", "").strip()
    data = HasilWP.objects.select_related("alternatif__wilayah_rt", "label").order_by("peringkat", "alternatif__kode")
    if label_dipilih:
        data = data.filter(label_id=label_dipilih)
    if q:
        data = data.filter(Q(alternatif__kode__icontains=q) | Q(alternatif__nama__icontains=q))
    jumlah_hasil = HasilWP.objects.count()
    halaman = Paginator(data, 25).get_page(request.GET.get("page"))
    terakhir = HasilWP.objects.select_related("dihitung_oleh").order_by("-dihitung_pada").first()
    return render(request, "penilaian/hasil.html", {
        "hasil": halaman,
        "halaman": halaman,
        "q": q,
        "dihitung_oleh": terakhir.dihitung_oleh if terakhir else None,
        "kedaluwarsa": layanan.hasil_kedaluwarsa(),
        "labels": LabelKelayakan.objects.annotate(jumlah=Count("hasil_wp")).order_by("urutan"),
        "label_dipilih": label_dipilih,
        "jumlah_hasil": jumlah_hasil,
        "belum_dihitung": Alternatif.objects.count() - jumlah_hasil,
        "dihitung_pada": HasilWP.objects.aggregate(t=Max("dihitung_pada"))["t"],
    })


@require_POST
@peran_diperlukan(ADMIN)
def hitung(request):
    try:
        ringkasan = layanan.hitung_dan_simpan(oleh=request.user)
    except layanan.PerhitunganGagal as error:
        messages.error(request, f"WP belum bisa dihitung: {error}")
    else:
        teks = f"WP dihitung untuk {ringkasan['jumlah']} keluarga."
        if ringkasan["belum_lengkap"]:
            teks += f" {ringkasan['belum_lengkap']} keluarga belum dinilai lengkap sehingga tidak ikut dihitung."
        messages.success(request, teks)
    return redirect("penilaian:hasil")


@peran_diperlukan(ADMIN, PIMPINAN)
def detail(request, pk):
    alternatif = get_object_or_404(Alternatif.objects.select_related("wilayah_rt"), pk=pk)
    tersimpan = HasilWP.objects.filter(alternatif=alternatif).select_related("label").first()
    try:
        rinci = layanan.rincian(alternatif)
    except layanan.PerhitunganGagal as error:
        rinci, pesan = None, str(error)
    else:
        pesan = None
    beda = bool(rinci and tersimpan and (abs(rinci["r"] - tersimpan.nilai_r) > 1e-9 or rinci["peringkat"] != tersimpan.peringkat))
    return render(request, "penilaian/hasil_detail.html", {
        "alternatif": alternatif, "rinci": rinci, "pesan": pesan, "tersimpan": tersimpan, "beda": beda,
        "hint_peringkat": f"dari {rinci['jumlah_alternatif']} keluarga" if rinci else "",
    })


@peran_diperlukan(ADMIN)
def pratinjau_ambang(request):
    labels = list(LabelKelayakan.objects.order_by("ambang_min_r"))
    nilai_r = list(HasilWP.objects.values_list("nilai_r", flat=True))
    batas, error = [], None
    for idx, lbl in enumerate(labels):
        if idx == 0:
            batas.append((lbl, 0.0))
            continue
        mentah = request.GET.get(f"batas_{lbl.pk}", str(lbl.ambang_min_r))
        try:
            nilai = float(mentah.replace(",", "."))
        except ValueError:
            error = f"Batas bawah {lbl.nama} bukan angka."
            nilai = float(lbl.ambang_min_r)
        batas.append((lbl, nilai))
    angka = [b for _, b in batas]
    if not error and (any(b <= a for a, b in zip(angka, angka[1:])) or (len(angka) > 1 and angka[-1] >= 1)):
        error = "Batas bawah harus naik berurutan dan di antara 0 dan 1."
    sebaran = None if error else layanan.sebaran_dengan_ambang(batas, nilai_r)
    return render(request, "penilaian/pratinjau_ambang.html", {
        "batas": batas, "sebaran": sebaran, "error": error, "jumlah": len(nilai_r),
    })
