from django.contrib import messages
from django.db.models import Count, Max
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.peran import ADMIN, PIMPINAN, peran_diperlukan
from kriteria.models import LabelKelayakan

from . import layanan
from .models import Alternatif, HasilWP


@peran_diperlukan(ADMIN, PIMPINAN)
def hasil(request):
    label_dipilih = request.GET.get("label", "")
    data = HasilWP.objects.select_related("alternatif__wilayah_rt", "label").order_by("peringkat", "alternatif__kode")
    if label_dipilih:
        data = data.filter(label_id=label_dipilih)
    jumlah_hasil = HasilWP.objects.count()
    return render(request, "penilaian/hasil.html", {
        "hasil": data,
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
        ringkasan = layanan.hitung_dan_simpan()
    except layanan.PerhitunganGagal as error:
        messages.error(request, f"WP belum bisa dihitung: {error}")
    else:
        teks = f"WP dihitung untuk {ringkasan['jumlah']} keluarga."
        if ringkasan["belum_lengkap"]:
            teks += f" {ringkasan['belum_lengkap']} keluarga belum dinilai lengkap sehingga tidak ikut dihitung."
        messages.success(request, teks)
    return redirect("penilaian:hasil")
