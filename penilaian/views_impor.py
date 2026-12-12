"""Import CSV data keluarga: unggah -> petakan kolom -> pratinjau -> simpan."""
from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render

from accounts.peran import ADMIN, PENILAI, peran_diperlukan
from kriteria.models import Kriteria

from . import impor
from .models import Alternatif, Penilaian, WilayahRT

SESI = "impor_alternatif"


def _data_sesi(request):
    return request.session.get(SESI)


def _kriteria_dengan_skala():
    return list(Kriteria.objects.aktif().prefetch_related("skala"))


@peran_diperlukan(ADMIN, PENILAI)
def unggah(request):
    if request.method == "POST":
        berkas = request.FILES.get("berkas")
        if not berkas:
            messages.error(request, "Pilih file CSV terlebih dahulu.")
        elif not berkas.name.lower().endswith(".csv"):
            messages.error(request, "File harus berformat .csv.")
        else:
            try:
                header, baris = impor.baca_csv(berkas.read())
            except impor.GagalBaca as error:
                messages.error(request, str(error))
            else:
                request.session[SESI] = {"nama_file": berkas.name, "header": header, "baris": baris}
                return redirect("penilaian:impor_petakan")
    return render(request, "penilaian/impor_unggah.html")


@peran_diperlukan(ADMIN, PENILAI)
def petakan(request):
    data = _data_sesi(request)
    if not data:
        return redirect("penilaian:impor_unggah")
    header = data["header"]
    kriteria = _kriteria_dengan_skala()

    if request.method == "POST":
        peta = {
            "kode": request.POST.get("kolom_kode", ""),
            "rt": request.POST.get("kolom_rt", ""),
            "kriteria": {str(k.pk): request.POST.get(f"kolom_{k.pk}", "") for k in kriteria},
        }
        kurang = [k.kode for k in kriteria if peta["kriteria"][str(k.pk)] not in header]
        if peta["kode"] not in header or peta["rt"] not in header:
            messages.error(request, "Pilih kolom untuk kode keluarga dan RT.")
        elif kurang:
            messages.error(request, f"Pilih kolom untuk kriteria: {', '.join(kurang)}.")
        else:
            data["peta"] = peta
            request.session[SESI] = data
            return redirect("penilaian:impor_pratinjau")
        tebakan = peta
    else:
        tebakan = data.get("peta") or {
            "kode": impor.tebak_kolom_khusus(header, {"kode", "id", "no", "kode_keluarga"}) or "",
            "rt": impor.tebak_kolom_khusus(header, {"rt", "wilayah", "nomor_rt"}) or "",
            "kriteria": {str(k.pk): impor.tebak_kolom(header, k.nama) or "" for k in kriteria},
        }

    baris_kriteria = [{"kriteria": k, "pilihan": tebakan["kriteria"].get(str(k.pk), "")} for k in kriteria]
    return render(request, "penilaian/impor_petakan.html", {
        "data": data, "header": header, "tebakan": tebakan, "baris_kriteria": baris_kriteria,
        "contoh": [[baris.get(h, "") for h in header] for baris in data["baris"][:3]],
    })


def _konversi_semua(data, kriteria):
    """Ubah setiap baris CSV menjadi rencana simpan beserta error per baris."""
    peta = data["peta"]
    sudah_ada = set(Alternatif.objects.values_list("kode", flat=True))
    hasil, kode_terlihat = [], set()
    for nomor, baris in enumerate(data["baris"], start=2):  # baris 1 = header
        kode = baris.get(peta["kode"], "").strip().upper()
        rencana = {"nomor": nomor, "kode": kode, "rt": impor.nomor_rt(baris.get(peta["rt"], "")),
                   "nilai": [], "error": [], "status": "baru"}
        if not kode:
            rencana["error"].append("kode kosong")
        elif kode in kode_terlihat:
            rencana["error"].append("kode dobel di file")
        kode_terlihat.add(kode)
        if kode in sudah_ada:
            rencana["status"] = "diperbarui"
        if not rencana["rt"]:
            rencana["error"].append("RT kosong")
        for k in kriteria:
            mentah = baris.get(peta["kriteria"][str(k.pk)], "")
            skala, error = impor.konversi_nilai(mentah, list(k.skala.all()))
            rencana["nilai"].append({"kriteria": k, "mentah": mentah, "skala": skala, "error": error})
            if error:
                rencana["error"].append(f"{k.kode}: {error}")
        hasil.append(rencana)
    return hasil


@peran_diperlukan(ADMIN, PENILAI)
def pratinjau(request):
    data = _data_sesi(request)
    if not data or "peta" not in data:
        return redirect("penilaian:impor_unggah")
    kriteria = _kriteria_dengan_skala()
    rencana = _konversi_semua(data, kriteria)
    valid = [r for r in rencana if not r["error"]]

    if request.method == "POST":
        with transaction.atomic():
            for r in valid:
                wilayah, _ = WilayahRT.objects.get_or_create(nomor_rt=r["rt"], nomor_rw="", kelurahan="")
                alternatif, _ = Alternatif.objects.update_or_create(kode=r["kode"], defaults={"wilayah_rt": wilayah})
                for n in r["nilai"]:
                    Penilaian.objects.update_or_create(
                        alternatif=alternatif, kriteria=n["kriteria"],
                        defaults={"skala": n["skala"], "penilai": request.user},
                    )
        request.session.pop(SESI, None)
        dilewati = len(rencana) - len(valid)
        messages.success(request, f"{len(valid)} keluarga berhasil diimport." + (f" {dilewati} baris dilewati karena error." if dilewati else ""))
        messages.warning(request, "Data penilaian berubah. Hitung ulang WP agar peringkat sesuai.")
        return redirect("penilaian:alternatif")

    return render(request, "penilaian/impor_pratinjau.html", {
        "data": data, "kriteria": kriteria, "rencana": rencana,
        "jumlah_valid": len(valid), "jumlah_error": len(rencana) - len(valid),
        "jumlah_diperbarui": sum(1 for r in valid if r["status"] == "diperbarui"),
    })


@peran_diperlukan(ADMIN, PENILAI)
def batal(request):
    if request.method == "POST":
        request.session.pop(SESI, None)
        messages.info(request, "Import dibatalkan.")
    return redirect("penilaian:alternatif")
