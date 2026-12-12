"""
Hapus SEMUA data keluarga, penilaian, dan hasil WP (kriteria, skala, label, dan akun tidak tersentuh).
Dipakai saat mengganti data dummy dengan data asli dari RT.

    python manage.py kosongkan_alternatif --ya
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from penilaian.models import Alternatif, HasilWP, Penilaian, WilayahRT


class Command(BaseCommand):
    help = "Hapus semua data keluarga, penilaian, dan hasil WP. Wajib memakai --ya."

    def add_arguments(self, parser):
        parser.add_argument("--ya", action="store_true", help="Konfirmasi penghapusan.")

    @transaction.atomic
    def handle(self, *args, ya=False, **options):
        jumlah = {
            "keluarga": Alternatif.objects.count(),
            "penilaian": Penilaian.objects.count(),
            "hasil WP": HasilWP.objects.count(),
        }
        if not ya:
            raise CommandError(
                f"Perintah ini menghapus {jumlah['keluarga']} keluarga, {jumlah['penilaian']} penilaian, "
                f"dan {jumlah['hasil WP']} hasil WP. Jalankan ulang dengan --ya untuk melanjutkan."
            )
        Alternatif.objects.all().delete()  # penilaian dan hasil WP ikut terhapus (CASCADE)
        wilayah = WilayahRT.objects.filter(alternatif__isnull=True).delete()[0]
        self.stdout.write(self.style.SUCCESS(
            f"Dihapus: {jumlah['keluarga']} keluarga, {jumlah['penilaian']} penilaian, "
            f"{jumlah['hasil WP']} hasil WP, {wilayah} wilayah RT kosong."
        ))
