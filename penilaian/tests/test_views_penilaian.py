from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.peran import PENILAI, PIMPINAN
from kriteria.models import Kriteria
from penilaian.models import Alternatif, Penilaian, WilayahRT


class FormPenilaianTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        self.penilai = get_user_model().objects.create_user(username="pen", password="uji-sandi-123")
        self.penilai.groups.set(Group.objects.filter(name=PENILAI))
        self.client.force_login(self.penilai)
        rt = WilayahRT.objects.create(nomor_rt="01")
        self.a1 = Alternatif.objects.create(kode="D001", wilayah_rt=rt)
        self.a2 = Alternatif.objects.create(kode="D002", wilayah_rt=rt)
        self.a3 = Alternatif.objects.create(kode="D003", wilayah_rt=rt)
        self.kriteria = list(Kriteria.objects.aktif())

    def isian_lengkap(self, nilai=1):
        return {f"kriteria_{k.pk}": k.skala.get(nilai=nilai).pk if k.skala.filter(nilai=nilai).exists() else k.skala.first().pk
                for k in self.kriteria}

    def test_pimpinan_ditolak(self):
        self.client.force_login(get_user_model().objects.create_user(username="pim"))
        get_user_model().objects.get(username="pim").groups.set(Group.objects.filter(name=PIMPINAN))
        self.assertEqual(self.client.get(reverse("penilaian:nilai", args=[self.a1.pk])).status_code, 403)

    def test_simpan_lengkap(self):
        resp = self.client.post(reverse("penilaian:nilai", args=[self.a1.pk]), self.isian_lengkap())
        self.assertRedirects(resp, reverse("penilaian:nilai", args=[self.a1.pk]), fetch_redirect_response=False)
        self.assertEqual(self.a1.penilaian.count(), 5)
        self.assertTrue(all(p.penilai == self.penilai for p in self.a1.penilaian.all()))

    def test_ubah_nilai_tidak_menggandakan(self):
        url = reverse("penilaian:nilai", args=[self.a1.pk])
        self.client.post(url, self.isian_lengkap(1))
        self.client.post(url, self.isian_lengkap(5))
        self.assertEqual(self.a1.penilaian.count(), 5)
        c1 = Kriteria.objects.get(kode="C1")
        self.assertEqual(self.a1.penilaian.get(kriteria=c1).skala.nilai, 5)

    def test_skala_milik_kriteria_lain_ditolak(self):
        c1, c2 = Kriteria.objects.get(kode="C1"), Kriteria.objects.get(kode="C2")
        isian = self.isian_lengkap()
        isian[f"kriteria_{c1.pk}"] = c2.skala.first().pk  # sengaja salah
        resp = self.client.post(reverse("penilaian:nilai", args=[self.a1.pk]), isian, follow=True)
        self.assertContains(resp, "Kriteria belum dipilih: C1")
        self.assertFalse(self.a1.penilaian.filter(kriteria=c1).exists())
        self.assertEqual(self.a1.penilaian.count(), 4)

    def test_simpan_dan_lanjut_ke_yang_belum_lengkap(self):
        for k in self.kriteria:  # D002 sudah lengkap, harus dilewati
            Penilaian.objects.create(alternatif=self.a2, kriteria=k, skala=k.skala.first())
        isian = self.isian_lengkap()
        isian["lanjut"] = "1"
        resp = self.client.post(reverse("penilaian:nilai", args=[self.a1.pk]), isian)
        self.assertRedirects(resp, reverse("penilaian:nilai", args=[self.a3.pk]), fetch_redirect_response=False)

    def test_lanjut_saat_semua_lengkap_kembali_ke_daftar(self):
        for alt in (self.a2, self.a3):
            for k in self.kriteria:
                Penilaian.objects.create(alternatif=alt, kriteria=k, skala=k.skala.first())
        isian = self.isian_lengkap()
        isian["lanjut"] = "1"
        resp = self.client.post(reverse("penilaian:nilai", args=[self.a1.pk]), isian)
        self.assertRedirects(resp, reverse("penilaian:alternatif"), fetch_redirect_response=False)

    def test_kriteria_nonaktif_tidak_ditampilkan(self):
        Kriteria.objects.filter(kode="C5").update(aktif=False)
        resp = self.client.get(reverse("penilaian:nilai", args=[self.a1.pk]))
        self.assertEqual([k.kode for k in resp.context["kriteria"]], ["C1", "C2", "C3", "C4"])
