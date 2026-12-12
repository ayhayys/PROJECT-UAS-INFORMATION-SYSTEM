from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse

from accounts.peran import ADMIN, PIMPINAN
from kriteria.models import Kriteria
from prediksi import pelatihan
from prediksi.models import ModelPrediksi
from prediksi.tests.test_pelatihan import FolderModelSementara, isi_data_contoh


def buat_user(username, *peran):
    user = get_user_model().objects.create_user(username=username, password="uji-sandi-123")
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


class HalamanModelTest(FolderModelSementara):
    def setUp(self):
        super().setUp()
        isi_data_contoh()
        self.client.force_login(buat_user("adm", ADMIN))

    def test_hanya_admin(self):
        self.client.force_login(buat_user("pim", PIMPINAN))
        self.assertEqual(self.client.get(reverse("prediksi:model")).status_code, 403)
        self.assertEqual(self.client.post(reverse("prediksi:latih"), {"random_state": 1}).status_code, 403)

    def test_latih_semua_lewat_form(self):
        resp = self.client.post(reverse("prediksi:latih"), {"random_state": "42", "kombinasi": "semua"}, follow=True)
        self.assertContains(resp, "4 model dilatih dengan random_state 42")
        self.assertEqual(len(resp.context["models"]), 4)
        self.assertContains(resp, "terbaik")

    def test_latih_satu_kombinasi(self):
        self.client.post(reverse("prediksi:latih"), {"random_state": "6", "kombinasi": "dt-0.30"})
        model = ModelPrediksi.objects.get()
        self.assertEqual((model.algoritma, str(model.rasio_uji), model.random_state), ("dt", "0.30", 6))

    def test_random_state_tidak_valid(self):
        resp = self.client.post(reverse("prediksi:latih"), {"random_state": "abc"}, follow=True)
        self.assertContains(resp, "bilangan bulat")
        self.assertFalse(ModelPrediksi.objects.exists())

    def test_pesan_jika_wp_kedaluwarsa(self):
        Kriteria.objects.filter(kode="C1").update(bobot=90)
        resp = self.client.post(reverse("prediksi:latih"), {"random_state": "1", "kombinasi": "semua"}, follow=True)
        self.assertContains(resp, "Hitung ulang WP")

    def test_detail_menampilkan_confusion_matrix(self):
        model = pelatihan.latih("mlp", "0.30", 42)
        resp = self.client.get(reverse("prediksi:model_detail", args=[model.pk]))
        self.assertContains(resp, "Confusion matrix")
        total = sum(sel["nilai"] for baris in resp.context["matriks"] for sel in baris["sel"])
        self.assertEqual(total, resp.context["berkas"]["jumlah_uji"])
        benar = sum(sel["nilai"] for baris in resp.context["matriks"] for sel in baris["sel"] if sel["diagonal"])
        self.assertAlmostEqual(benar / total, float(model.akurasi), places=3)

    def test_detail_jika_file_hilang(self):
        model = pelatihan.latih("dt", "0.20", 1)
        (Path(settings.BASE_DIR) / model.path_file).unlink()
        resp = self.client.get(reverse("prediksi:model_detail", args=[model.pk]))
        self.assertContains(resp, "File model tidak ditemukan")

    def test_aktifkan_dan_hapus(self):
        a = pelatihan.latih("mlp", "0.30", 1)  # otomatis aktif
        b = pelatihan.latih("dt", "0.30", 1)
        self.client.post(reverse("prediksi:aktifkan", args=[b.pk]))
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual((a.aktif, b.aktif), (False, True))
        self.client.post(reverse("prediksi:hapus", args=[a.pk]))
        self.assertFalse(ModelPrediksi.objects.filter(pk=a.pk).exists())

    def test_menu_model_muncul_untuk_admin(self):
        self.assertContains(self.client.get(reverse("dashboard")), "Model Prediksi")
