"""
Isi awal kriteria, skala, dan label kelayakan (usulan PRD, sebelum wawancara narasumber).

    python manage.py seed_awal           # hanya membuat yang belum ada
    python manage.py seed_awal --timpa   # menimpa nilai dengan data di file ini

Setelah wawancara, ubah bobot/skala/ambang lewat halaman Kriteria, bukan lewat file ini.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from kriteria.models import Kriteria, LabelKelayakan, SkalaKriteria

JT = 1_000_000

# (kode, nama, tipe, bobot, [(nilai, keterangan, batas_bawah, batas_atas), ...])
KRITERIA = [
    ("C1", "Penghasilan keluarga per bulan", Kriteria.TIPE_COST, "30", [
        (1, "Kurang dari Rp1 juta", 0, 1 * JT),
        (2, "Rp1 juta - kurang dari Rp2 juta", 1 * JT, 2 * JT),
        (3, "Rp2 juta - kurang dari Rp3 juta", 2 * JT, 3 * JT),
        (4, "Rp3 juta - kurang dari Rp4 juta", 3 * JT, 4 * JT),
        (5, "Rp4 juta atau lebih", 4 * JT, None),
    ]),
    ("C2", "Jumlah tanggungan", Kriteria.TIPE_BENEFIT, "25", [
        (1, "1 orang", 1, 2),
        (2, "2 orang", 2, 3),
        (3, "3 orang", 3, 4),
        (4, "4 orang", 4, 5),
        (5, "5 orang atau lebih", 5, None),
    ]),
    ("C3", "Kondisi rumah (lantai, dinding, atap)", Kriteria.TIPE_BENEFIT, "20", [
        (1, "Permanen", None, None),
        (3, "Semi permanen", None, None),
        (5, "Tidak layak (lantai tanah, dinding bambu/papan)", None, None),
    ]),
    ("C4", "Pekerjaan kepala keluarga", Kriteria.TIPE_BENEFIT, "10", [
        (1, "Pekerjaan tetap", None, None),
        (2, "Usaha kecil", None, None),
        (3, "Karyawan kontrak", None, None),
        (4, "Serabutan/buruh harian", None, None),
        (5, "Tidak bekerja", None, None),
    ]),
    ("C5", "Kepemilikan aset (kendaraan, tanah, tabungan)", Kriteria.TIPE_COST, "15", [
        (1, "Tidak punya", None, None),
        (3, "Motor saja", None, None),
        (5, "Mobil/tanah/tabungan besar", None, None),
    ]),
]

# (nama, ambang_min_r, ambang_max_r, urutan) - ambang sementara di PRD
LABEL = [
    ("Layak", "0.670", "1.000", 1),
    ("Dipertimbangkan", "0.330", "0.670", 2),
    ("Tidak Layak", "0.000", "0.330", 3),
]


def _dec(value):
    return None if value is None else Decimal(str(value))


class Command(BaseCommand):
    help = "Isi awal kriteria, skala, dan label kelayakan (usulan PRD)."

    def add_arguments(self, parser):
        parser.add_argument("--timpa", action="store_true", help="Timpa data yang sudah ada dengan nilai seed.")

    @transaction.atomic
    def handle(self, *args, timpa=False, **options):
        simpan = "update_or_create" if timpa else "get_or_create"
        dibuat = 0

        for urutan, (kode, nama, tipe, bobot, skala) in enumerate(KRITERIA, start=1):
            kriteria, baru = getattr(Kriteria.objects, simpan)(
                kode=kode,
                defaults={"nama": nama, "tipe": tipe, "bobot": Decimal(bobot), "urutan": urutan, "aktif": True},
            )
            dibuat += baru
            for nilai, keterangan, bawah, atas in skala:
                _, baru = getattr(SkalaKriteria.objects, simpan)(
                    kriteria=kriteria,
                    nilai=nilai,
                    defaults={"keterangan": keterangan, "batas_bawah": _dec(bawah), "batas_atas": _dec(atas)},
                )
                dibuat += baru

        for nama, ambang_min, ambang_max, urutan in LABEL:
            _, baru = getattr(LabelKelayakan.objects, simpan)(
                nama=nama,
                defaults={"ambang_min_r": Decimal(ambang_min), "ambang_max_r": Decimal(ambang_max), "urutan": urutan},
            )
            dibuat += baru

        self.stdout.write(self.style.SUCCESS(
            f"Seed selesai: {dibuat} data baru. "
            f"Total {Kriteria.objects.count()} kriteria, {SkalaKriteria.objects.count()} skala, "
            f"{LabelKelayakan.objects.count()} label."
        ))
