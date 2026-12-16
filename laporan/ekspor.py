"""Pembuat berkas laporan: Excel (openpyxl) dan PDF (xhtml2pdf). Input: DataLaporan dari data.py."""
from io import BytesIO

from django.template.loader import render_to_string
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from xhtml2pdf import pisa

JUDUL = "Laporan Kelayakan Penerima Bantuan Pangan Tingkat RT"

_HEADER_FONT = Font(bold=True, color="FFFFFF")
_HEADER_FILL = PatternFill("solid", fgColor="164A41")
_GARIS = Side(style="thin", color="CBD5E1")
_KOTAK = Border(left=_GARIS, right=_GARIS, top=_GARIS, bottom=_GARIS)


class EksporGagal(Exception):
    pass


def _tulis_tabel(ws, baris_awal, header, isi, format_kolom=None):
    """Tulis header bergaya dan isi tabel mulai baris_awal. format_kolom: {indeks kolom: number_format}."""
    format_kolom = format_kolom or {}
    for c, teks in enumerate(header, start=1):
        sel = ws.cell(row=baris_awal, column=c, value=teks)
        sel.font, sel.fill, sel.border = _HEADER_FONT, _HEADER_FILL, _KOTAK
        sel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r, data in enumerate(isi, start=baris_awal + 1):
        for c, nilai in enumerate(data, start=1):
            sel = ws.cell(row=r, column=c, value=nilai)
            sel.border = _KOTAK
            if c in format_kolom:
                sel.number_format = format_kolom[c]
    for c, teks in enumerate(header, start=1):
        panjang = max([len(str(teks))] + [len(str(d[c - 1])) for d in isi if d[c - 1] is not None])
        ws.column_dimensions[get_column_letter(c)].width = min(max(panjang + 2, 8), 40)


def _judul_sheet(ws, judul, laporan):
    ws["A1"] = judul
    ws["A1"].font = Font(bold=True, size=14)
    dihitung = timezone.localtime(laporan.dihitung_pada).strftime("%d-%m-%Y %H:%M") if laporan.dihitung_pada else "-"
    ws["A2"] = f"WP terakhir dihitung: {dihitung}  |  Dicetak: {timezone.localtime(laporan.dibuat_pada).strftime('%d-%m-%Y %H:%M')}"
    ws["A2"].font = Font(italic=True, color="64748B")


def buat_excel(laporan):
    if laporan.kosong:
        raise EksporGagal("Belum ada hasil perhitungan WP untuk dilaporkan.")
    wb = Workbook()

    ws = wb.active
    ws.title = "Peringkat"
    _judul_sheet(ws, JUDUL, laporan)
    kode_kriteria = [k["kode"] for k in laporan.kriteria]
    identitas = ["Peringkat", "Kode", *(["Nama"] if laporan.ada_nama else []), "Wilayah"]
    header = [*identitas, *kode_kriteria, "Vektor S", "Vektor V", "Skor R", "Label"]
    isi = [[b["peringkat"], b["kode"], *([b["nama"]] if laporan.ada_nama else []), b["wilayah"],
            *b["nilai"], b["s"], b["v"], b["r"], b["label"].nama]
           for b in laporan.baris]
    awal_angka = len(identitas) + len(kode_kriteria) + 1
    _tulis_tabel(ws, 4, header, isi, {awal_angka: "0.0000", awal_angka + 1: "0.0000", awal_angka + 2: "0.000"})
    ws.freeze_panes = f"{get_column_letter(len(identitas) + 1)}5"
    ws.auto_filter.ref = f"A4:{get_column_letter(len(header))}{4 + len(isi)}"

    ws = wb.create_sheet("Bobot Kriteria")
    _judul_sheet(ws, "Bobot Kriteria", laporan)
    _tulis_tabel(ws, 4, ["Kode", "Kriteria", "Tipe", "Bobot", "Bobot ternormalisasi"],
                 [[k["kode"], k["nama"], k["tipe"], k["bobot"], k["bobot_normal"]] for k in laporan.kriteria],
                 {5: "0.0000"})
    ws.freeze_panes = "A5"

    ws = wb.create_sheet("Ringkasan")
    _judul_sheet(ws, "Ringkasan Sebaran Label", laporan)
    _tulis_tabel(ws, 4, ["Label", "Rentang skor R", "Jumlah keluarga", "Persentase (%)"],
                 [[s["label"].nama, f"{s['ambang_min']:.2f} - {s['ambang_max']:.2f}", s["jumlah"], s["persen"]]
                  for s in laporan.sebaran])
    akhir = 5 + len(laporan.sebaran)
    ws.cell(row=akhir, column=1, value="Total").font = Font(bold=True)
    ws.cell(row=akhir, column=3, value=laporan.jumlah_keluarga).font = Font(bold=True)
    if laporan.belum_berperingkat:
        ws.cell(row=akhir + 2, column=1,
                value=f"{laporan.belum_berperingkat} keluarga belum masuk peringkat (penilaian belum lengkap atau WP belum dihitung ulang).")

    keluaran = BytesIO()
    wb.save(keluaran)
    return keluaran.getvalue()


def buat_pdf(laporan):
    if laporan.kosong:
        raise EksporGagal("Belum ada hasil perhitungan WP untuk dilaporkan.")
    html = render_to_string("laporan/pdf.html", {"laporan": laporan, "judul": JUDUL})
    keluaran = BytesIO()
    status = pisa.CreatePDF(html, dest=keluaran, encoding="utf-8")
    if status.err:
        raise EksporGagal("PDF gagal dibuat.")
    return keluaran.getvalue()
