from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.peran import ADMIN, PENILAI, PIMPINAN
from kriteria.models import Kriteria, LabelKelayakan
from penilaian.models import Alternatif, Penilaian, WilayahRT


def buat_user(username, *peran):
    user = get_user_model().objects.create_user(username=username, password="uji-sandi-123")
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


class AlternatifTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        self.client.force_login(buat_user("pen", PENILAI))
        self.rt1 = WilayahRT.objects.create(nomor_rt="01")
        self.rt2 = WilayahRT.objects.create(nomor_rt="02")
        self.a1 = Alternatif.objects.create(kode="D001", wilayah_rt=self.rt1)
        self.a2 = Alternatif.objects.create(kode="D002", wilayah_rt=self.rt2)
        for k in Kriteria.objects.aktif():  # D001 dinilai lengkap
            Penilaian.objects.create(alternatif=self.a1, kriteria=k, skala=k.skala.first())

    def kode_di(self, resp):
        return [a.kode for a in resp.context["alternatif"]]

    def test_pimpinan_ditolak(self):
        self.client.force_login(buat_user("pim", PIMPINAN))
        self.assertEqual(self.client.get(reverse("penilaian:alternatif")).status_code, 403)

    def test_daftar_dan_filter(self):
        url = reverse("penilaian:alternatif")
        self.assertEqual(self.kode_di(self.client.get(url)), ["D001", "D002"])
        self.assertEqual(self.kode_di(self.client.get(url, {"q": "002"})), ["D002"])
        self.assertEqual(self.kode_di(self.client.get(url, {"rt": self.rt1.pk})), ["D001"])
        self.assertEqual(self.kode_di(self.client.get(url, {"status": "lengkap"})), ["D001"])
        self.assertEqual(self.kode_di(self.client.get(url, {"status": "belum"})), ["D002"])

    def test_tambah_membuat_wilayah_otomatis(self):
        resp = self.client.post(reverse("penilaian:alternatif_tambah"), {
            "kode": "k010", "nomor_rt": "03", "nomor_rw": "05", "kelurahan": "Sisir", "label_narasumber": "",
        })
        self.assertRedirects(resp, reverse("penilaian:alternatif"), fetch_redirect_response=False)
        baru = Alternatif.objects.get(kode="K010")
        self.assertEqual(str(baru.wilayah_rt), "RT 03 / RW 05")
        self.assertIsNone(baru.label_narasumber)

    def test_wilayah_yang_sama_dipakai_ulang(self):
        self.client.post(reverse("penilaian:alternatif_tambah"), {"kode": "K011", "nomor_rt": "01", "nomor_rw": "", "kelurahan": ""})
        self.assertEqual(WilayahRT.objects.filter(nomor_rt="01").count(), 1)

    def test_kode_dobel_ditolak(self):
        resp = self.client.post(reverse("penilaian:alternatif_tambah"), {"kode": "d001", "nomor_rt": "01"})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("kode"))

    def test_ubah_label_narasumber(self):
        layak = LabelKelayakan.objects.get(nama="Layak")
        self.client.post(reverse("penilaian:alternatif_ubah", args=[self.a2.pk]), {
            "kode": "D002", "nomor_rt": "02", "nomor_rw": "", "kelurahan": "", "label_narasumber": layak.pk,
        })
        self.a2.refresh_from_db()
        self.assertEqual(self.a2.label_narasumber, layak)

    def test_hapus_ikut_menghapus_penilaian(self):
        self.client.post(reverse("penilaian:alternatif_hapus", args=[self.a1.pk]))
        self.assertFalse(Alternatif.objects.filter(kode="D001").exists())
        self.assertEqual(Penilaian.objects.count(), 0)

    def test_menu_data_keluarga_muncul(self):
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, "Data Keluarga")

    def test_admin_juga_bisa(self):
        self.client.force_login(buat_user("adm", ADMIN))
        self.assertEqual(self.client.get(reverse("penilaian:alternatif")).status_code, 200)
