"""
Buat 3 akun contoh untuk development dan demo: admin_demo, penilai_demo, pimpinan_demo.

Password diambil dari DEMO_PASSWORD di file .env masing-masing anggota (tidak pernah ditulis di repo).

    python manage.py buat_akun_demo            # buat akun yang belum ada
    python manage.py buat_akun_demo --reset    # set ulang password semua akun demo
"""
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.peran import ADMIN, PENILAI, PIMPINAN

AKUN = [
    ("admin_demo", "Admin Demo", ADMIN),
    ("penilai_demo", "Penilai Demo", PENILAI),
    ("pimpinan_demo", "Pimpinan Demo", PIMPINAN),
]


class Command(BaseCommand):
    help = "Buat akun contoh admin_demo, penilai_demo, pimpinan_demo (password dari DEMO_PASSWORD di .env)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Set ulang password akun demo yang sudah ada.")

    @transaction.atomic
    def handle(self, *args, reset=False, **options):
        password = os.getenv("DEMO_PASSWORD", "")
        if len(password) < 8:
            raise CommandError("Isi DEMO_PASSWORD di file .env (minimal 8 karakter), lalu jalankan lagi.")

        User = get_user_model()
        for username, nama, nama_peran in AKUN:
            grup = Group.objects.get(name=nama_peran)
            user, baru = User.objects.get_or_create(username=username, defaults={"first_name": nama})
            if baru or reset:
                user.set_password(password)
            # Admin aplikasi juga boleh membuka /admin/ Django (bukan superuser)
            user.is_staff = nama_peran == ADMIN
            user.save()
            user.groups.set([grup])
            status = "dibuat" if baru else ("password diset ulang" if reset else "sudah ada")
            self.stdout.write(f"{username} ({nama_peran}): {status}")

        self.stdout.write(self.style.SUCCESS("Akun demo siap. Password sesuai DEMO_PASSWORD di .env."))
