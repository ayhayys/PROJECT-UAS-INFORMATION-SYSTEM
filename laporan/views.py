from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.peran import PIMPINAN, peran_diperlukan

from . import data, ekspor

TIPE_EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _nama_berkas(ekstensi):
    return f"laporan-kelayakan-{timezone.localtime().strftime('%Y%m%d-%H%M')}.{ekstensi}"


@peran_diperlukan(PIMPINAN)
def index(request):
    return render(request, "laporan/index.html", {"laporan": data.kumpulkan()})


def _unduh(request, pembuat, tipe, ekstensi):
    try:
        isi = pembuat(data.kumpulkan())
    except ekspor.EksporGagal as error:
        messages.error(request, str(error))
        return redirect("laporan:index")
    respons = HttpResponse(isi, content_type=tipe)
    respons["Content-Disposition"] = f'attachment; filename="{_nama_berkas(ekstensi)}"'
    return respons


@peran_diperlukan(PIMPINAN)
def excel(request):
    return _unduh(request, ekspor.buat_excel, TIPE_EXCEL, "xlsx")


@peran_diperlukan(PIMPINAN)
def pdf(request):
    return _unduh(request, ekspor.buat_pdf, "application/pdf", "pdf")
