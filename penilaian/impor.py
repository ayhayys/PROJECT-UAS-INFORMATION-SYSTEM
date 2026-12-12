"""
Fungsi bantu import CSV data keluarga. Tidak menyentuh database, jadi mudah diuji.

Konversi nilai mentah ke skala kriteria:
- Kriteria angka (skalanya punya batas, mis. penghasilan): angka dicari pada rentang
  batas_bawah (inklusif) sampai batas_atas (eksklusif; kosong = tak terbatas).
- Kriteria kategori (tanpa batas, mis. kondisi rumah): teks dicocokkan dengan keterangan skala
  (sama persis atau awal keterangan, tanpa membedakan huruf besar/kecil), atau langsung angka nilai skala.
"""
import csv
import io
import re
from decimal import Decimal, InvalidOperation

MAKS_UKURAN = 1024 * 1024  # 1 MB, cukup untuk ratusan keluarga


class GagalBaca(Exception):
    pass


def baca_csv(isi_bytes):
    """Kembalikan (header, baris) dari isi file CSV. Mendukung pemisah koma atau titik koma."""
    if len(isi_bytes) > MAKS_UKURAN:
        raise GagalBaca("File terlalu besar (maksimal 1 MB).")
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            teks = isi_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if not teks.strip():
        raise GagalBaca("File kosong.")
    try:
        dialek = csv.Sniffer().sniff(teks.splitlines()[0], delimiters=",;")
    except csv.Error:
        dialek = csv.excel
    pembaca = csv.DictReader(io.StringIO(teks), dialect=dialek)
    header = [h.strip() for h in (pembaca.fieldnames or []) if h and h.strip()]
    if len(header) < 2:
        raise GagalBaca("Header CSV tidak terbaca. Pastikan baris pertama berisi nama kolom.")
    baris = []
    for mentah in pembaca:
        bersih = {(k or "").strip(): (v or "").strip() for k, v in mentah.items() if k}
        if any(bersih.values()):
            baris.append(bersih)
    if not baris:
        raise GagalBaca("Tidak ada baris data di bawah header.")
    return header, baris


def _token(teks):
    return {t for t in re.split(r"[^a-z0-9]+", teks.lower()) if len(t) >= 3}


def tebak_kolom(header, nama_kriteria):
    """Tebak kolom CSV untuk sebuah kriteria berdasarkan kata yang sama. None jika tidak ada."""
    target = _token(nama_kriteria)
    terbaik, skor_terbaik = None, 0
    for kolom in header:
        skor = len(_token(kolom) & target)
        if skor > skor_terbaik:
            terbaik, skor_terbaik = kolom, skor
    return terbaik


def tebak_kolom_khusus(header, kata):
    for kolom in header:
        if kolom.strip().lower() in kata:
            return kolom
    return None


def parse_angka(teks):
    """'3500000', 'Rp3.500.000', '3.500.000,50' -> Decimal. None jika bukan angka."""
    t = re.sub(r"(?i)rp|\s", "", teks or "")
    if not t:
        return None
    if "," in t:  # format Indonesia: titik ribuan, koma desimal
        t = t.replace(".", "").replace(",", ".")
    elif t.count(".") > 1 or re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


def nomor_rt(teks):
    """'RT 01' -> '01', '1' -> '01', '' -> ''."""
    angka = re.findall(r"\d+", teks or "")
    return angka[0].zfill(2) if angka else (teks or "").strip()


def konversi_nilai(teks, daftar_skala):
    """Cari skala yang cocok untuk nilai mentah. Kembalikan (skala, pesan_error)."""
    if not (teks or "").strip():
        return None, "kosong"
    pakai_batas = any(s.batas_bawah is not None or s.batas_atas is not None for s in daftar_skala)
    if pakai_batas:
        angka = parse_angka(teks)
        if angka is None:
            return None, f'"{teks}" bukan angka'
        for s in daftar_skala:
            bawah_ok = s.batas_bawah is None or angka >= s.batas_bawah
            atas_ok = s.batas_atas is None or angka < s.batas_atas
            if bawah_ok and atas_ok:
                return s, None
        return None, f"{teks} di luar rentang skala"

    dicari = teks.strip().lower()
    for s in daftar_skala:
        keterangan = s.keterangan.strip().lower()
        if keterangan == dicari or keterangan.startswith(dicari):
            return s, None
    if dicari.isdigit():
        for s in daftar_skala:
            if s.nilai == int(dicari):
                return s, None
    return None, f'"{teks}" tidak cocok dengan skala'
