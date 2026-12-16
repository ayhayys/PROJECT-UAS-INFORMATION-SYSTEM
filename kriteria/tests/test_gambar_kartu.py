import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.peran import ADMIN
from kriteria.models import Kriteria

PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


def gambar(nama="foto.png", isi=PNG_1PX, tipe="image/png"):
    return SimpleUploadedFile(nama, isi, content_type=tipe)


class GambarKartuTest(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        pengaturan = override_settings(MEDIA_ROOT=self.media)
        pengaturan.enable()
        self.addCleanup(pengaturan.disable)
        call_command("seed_awal", stdout=StringIO())
        self.c1 = Kriteria.objects.get(kode="C1")
        admin = get_user_model().objects.create_user(username="adm", password="uji-sandi-123")
        admin.groups.set(Group.objects.filter(name=ADMIN))
        self.client.force_login(admin)

    def kirim(self, **tambahan):
        data = {"kode": "C1", "nama": self.c1.nama, "tipe": self.c1.tipe, "bobot": "30", "urutan": "1", "aktif": "on"}
        data.update(tambahan)
        return self.client.post(reverse("kriteria:ubah", args=[self.c1.pk]), data)

    def test_unggah_tampil_di_beranda_lalu_ganti_dan_hapus(self):
        self.assertRedirects(self.kirim(gambar=gambar()), reverse("kriteria:daftar"))
        self.c1.refresh_from_db()
        lama = Path(self.media) / self.c1.gambar.name
        self.assertTrue(lama.exists())
        self.assertContains(self.client.get(reverse("home")), self.c1.gambar.url)

        self.kirim(gambar=gambar("baru.png"))  # ganti: file lama ikut dihapus
        self.c1.refresh_from_db()
        self.assertFalse(lama.exists())
        baru = Path(self.media) / self.c1.gambar.name
        self.assertTrue(baru.exists())

        self.kirim(hapus_gambar="on")  # hapus
        self.c1.refresh_from_db()
        self.assertFalse(self.c1.gambar)
        self.assertFalse(baru.exists())

    def test_simpan_tanpa_file_tidak_menghapus_gambar(self):
        self.kirim(gambar=gambar())
        self.kirim(nama="Penghasilan baru")
        self.c1.refresh_from_db()
        self.assertTrue(self.c1.gambar)

    def test_tolak_bukan_gambar_dan_terlalu_besar(self):
        resp = self.kirim(gambar=gambar("data.png", b"bukan gambar", "text/plain"))
        self.assertContains(resp, "File harus berupa gambar")
        resp = self.kirim(gambar=gambar("skrip.svg", b"<svg/>", "image/svg+xml"))
        self.assertEqual(resp.status_code, 200)  # ekstensi SVG ditolak
        resp = self.kirim(gambar=gambar("besar.png", PNG_1PX + b"0" * (2 * 1024 * 1024)))
        self.assertContains(resp, "maksimal 2 MB")
        self.c1.refresh_from_db()
        self.assertFalse(self.c1.gambar)
