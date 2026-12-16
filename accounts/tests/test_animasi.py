"""GSAP hanya dimuat di halaman yang memakai animasi, dan filenya ada di static (tanpa CDN)."""
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.peran import ADMIN
from penilaian.models import Alternatif, WilayahRT

GSAP = "vendor/gsap/gsap.min.js"


class AnimasiTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        admin = get_user_model().objects.create_user(username="adm", password="uji-sandi-123")
        admin.groups.set(Group.objects.filter(name=ADMIN))
        self.client.force_login(admin)

    def test_file_gsap_tersimpan_lokal(self):
        for nama in ("gsap.min.js", "ScrollTrigger.min.js"):
            self.assertTrue((Path(settings.BASE_DIR) / "static" / "vendor" / "gsap" / nama).exists())

    def test_dimuat_di_halaman_beranimasi(self):
        for url in (reverse("home"), reverse("prediksi:cek"), reverse("dashboard"),
                    reverse("penilaian:hasil"), reverse("laporan:index")):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertContains(resp, GSAP)
                self.assertContains(resp, "prefers-reduced-motion")

    def test_tidak_dimuat_di_form_kerja(self):
        alt = Alternatif.objects.create(kode="A001", wilayah_rt=WilayahRT.objects.create(nomor_rt="01"))
        for url in (reverse("penilaian:nilai", args=[alt.pk]), reverse("kriteria:daftar"), reverse("penilaian:impor_unggah")):
            with self.subTest(url=url):
                self.assertNotContains(self.client.get(url), GSAP)

    def test_atribut_animasi_di_beranda(self):
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, 'data-animasi-grup="kanan"')
        self.assertContains(resp, "data-parallaks")
