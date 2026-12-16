from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from accounts.peran import ADMIN, PENILAI, peran_diperlukan
from kriteria.models import Kriteria, SkalaKriteria

from .models import Alternatif, Penilaian
from .views_alternatif import alternatif_dengan_progres


def _berikutnya_belum_lengkap(sekarang, jumlah_kriteria):
    """Keluarga berikutnya (urut kode) yang belum dinilai lengkap, selain yang sekarang."""
    belum = alternatif_dengan_progres().filter(jumlah_nilai__lt=jumlah_kriteria).exclude(pk=sekarang.pk).order_by("kode")
    return belum.filter(kode__gt=sekarang.kode).first() or belum.first()


@peran_diperlukan(ADMIN, PENILAI)
def nilai(request, pk):
    alternatif = get_object_or_404(Alternatif.objects.select_related("wilayah_rt"), pk=pk)
    kriteria = list(Kriteria.objects.aktif().prefetch_related("skala"))
    terpilih = dict(alternatif.penilaian.values_list("kriteria_id", "skala_id"))

    if request.method == "POST":
        dipilih, kosong = {}, []
        for k in kriteria:
            skala_id = request.POST.get(f"kriteria_{k.pk}")
            if not skala_id:
                kosong.append(k.kode)
                continue
            # Hanya skala milik kriteria ini yang diterima
            skala = SkalaKriteria.objects.filter(pk=skala_id, kriteria=k).first()
            if skala is None:
                kosong.append(k.kode)
                continue
            dipilih[k] = skala
        with transaction.atomic():
            for k, skala in dipilih.items():
                Penilaian.objects.update_or_create(
                    alternatif=alternatif, kriteria=k, defaults={"skala": skala, "penilai": request.user}
                )
        if dipilih:
            messages.success(request, f"Penilaian {alternatif.kode} disimpan ({len(dipilih)} kriteria).")
            messages.warning(request, "Data penilaian berubah. Hitung ulang WP agar peringkat sesuai.")
        if kosong:
            messages.error(request, f"Kriteria belum dipilih: {', '.join(kosong)}.")
        elif "lanjut" in request.POST:
            berikutnya = _berikutnya_belum_lengkap(alternatif, len(kriteria))
            if berikutnya:
                return redirect("penilaian:nilai", pk=berikutnya.pk)
            messages.info(request, "Semua keluarga sudah dinilai lengkap.")
            return redirect("penilaian:alternatif")
        return redirect("penilaian:nilai", pk=alternatif.pk)

    return render(request, "penilaian/nilai.html", {
        "alternatif": alternatif,
        "kriteria": kriteria,
        "skala_terpilih": set(terpilih.values()),
        "jumlah_terisi": sum(1 for k in kriteria if k.pk in terpilih),
        "terakhir": alternatif.penilaian.select_related("penilai").order_by("-dinilai_pada").first(),
    })
