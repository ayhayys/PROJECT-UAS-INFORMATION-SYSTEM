from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.peran import ADMIN, PENILAI
from kriteria.models import Kriteria, LabelKelayakan, SkalaKriteria
from penilaian.models import Alternatif, Penilaian, WilayahRT


def buat_user(username, *peran):
    user = get_user_model().objects.create_user(username=username, password="uji-sandi-123")
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


def data_formset(prefix, baris, total_awal):
    """Susun POST formset Django dari list dict per baris."""
    data = {
        f"{prefix}-TOTAL_FORMS": str(len(baris)),
        f"{prefix}-INITIAL_FORMS": str(total_awal),
        f"{prefix}-MIN_NUM_FORMS": "0",
        f"{prefix}-MAX_NUM_FORMS": "1000",
    }
    for i, isi in enumerate(baris):
        for kunci, nilai in isi.items():
            data[f"{prefix}-{i}-{kunci}"] = "" if nilai is None else str(nilai)
    return data


class SkalaTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        self.client.force_login(buat_user("adm", ADMIN))
        self.c3 = Kriteria.objects.get(kode="C3")  # kondisi rumah: nilai 1, 3, 5
        self.url = reverse("kriteria:skala", args=[self.c3.pk])

    def baris_lama(self, ubah=None):
        ubah = ubah or {}
        baris = []
        for s in self.c3.skala.order_by("nilai"):
            isi = {"id": s.pk, "kriteria": self.c3.pk, "nilai": s.nilai, "keterangan": s.keterangan,
                   "batas_bawah": None, "batas_atas": None}
            isi.update(ubah.get(s.nilai, {}))
            baris.append(isi)
        return baris

    def test_penilai_ditolak(self):
        self.client.force_login(buat_user("pen", PENILAI))
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.get(reverse("kriteria:label")).status_code, 403)

    def test_tambah_nilai_skala(self):
        baris = self.baris_lama() + [{"kriteria": self.c3.pk, "nilai": 4, "keterangan": "Rusak sedang"}]
        resp = self.client.post(self.url, data_formset("skala", baris, 3))
        self.assertRedirects(resp, self.url, fetch_redirect_response=False)
        self.assertEqual(sorted(self.c3.skala.values_list("nilai", flat=True)), [1, 3, 4, 5])

    def test_nilai_dobel_ditolak(self):
        baris = self.baris_lama() + [{"kriteria": self.c3.pk, "nilai": 3, "keterangan": "Dobel"}]
        resp = self.client.post(self.url, data_formset("skala", baris, 3))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.c3.skala.count(), 3)

    def test_batas_atas_lebih_kecil_ditolak(self):
        baris = self.baris_lama({1: {"batas_bawah": 500, "batas_atas": 100}})
        resp = self.client.post(self.url, data_formset("skala", baris, 3))
        self.assertContains(resp, "Batas atas harus lebih besar")

    def test_skala_dipakai_tidak_bisa_dihapus(self):
        skala3 = self.c3.skala.get(nilai=3)
        alt = Alternatif.objects.create(kode="D001", wilayah_rt=WilayahRT.objects.create(nomor_rt="01"))
        Penilaian.objects.create(alternatif=alt, kriteria=self.c3, skala=skala3)
        resp = self.client.post(self.url, data_formset("skala", self.baris_lama({3: {"DELETE": "on"}}), 3))
        self.assertContains(resp, "sudah dipakai di 1 penilaian")
        self.assertTrue(SkalaKriteria.objects.filter(pk=skala3.pk).exists())

    def test_skala_belum_dipakai_bisa_dihapus(self):
        resp = self.client.post(self.url, data_formset("skala", self.baris_lama({5: {"DELETE": "on"}}), 3))
        self.assertRedirects(resp, self.url, fetch_redirect_response=False)
        self.assertEqual(sorted(self.c3.skala.values_list("nilai", flat=True)), [1, 3])

    def test_kriteria_baru_tanpa_skala_diperingatkan(self):
        Kriteria.objects.create(kode="C6", nama="Anggota rentan", tipe=Kriteria.TIPE_BENEFIT, bobot=Decimal("10"), urutan=6)
        resp = self.client.get(reverse("kriteria:daftar"))
        self.assertContains(resp, "belum punya skala")
        self.assertEqual([k.kode for k in resp.context["tanpa_skala"]], ["C6"])


class AmbangLabelTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        self.client.force_login(buat_user("adm", ADMIN))
        self.url = reverse("kriteria:label")
        self.labels = list(LabelKelayakan.objects.order_by("ambang_min_r"))  # Tidak Layak, Dipertimbangkan, Layak

    def kirim(self, ambang):
        baris = [{"id": lbl.pk, "nama": lbl.nama, "ambang_min_r": a, "ambang_max_r": b}
                 for lbl, (a, b) in zip(self.labels, ambang)]
        return self.client.post(self.url, data_formset("label", baris, len(baris)))

    def test_ambang_valid_tersimpan(self):
        resp = self.kirim([("0", "0.4"), ("0.4", "0.7"), ("0.7", "1")])
        self.assertRedirects(resp, self.url, fetch_redirect_response=False)
        self.assertEqual(LabelKelayakan.objects.get(nama="Layak").ambang_min_r, Decimal("0.700"))

    def test_ada_celah_ditolak(self):
        resp = self.kirim([("0", "0.3"), ("0.4", "0.7"), ("0.7", "1")])
        self.assertContains(resp, "Ada celah")
        self.assertEqual(LabelKelayakan.objects.get(nama="Layak").ambang_min_r, Decimal("0.670"))

    def test_tumpang_tindih_ditolak(self):
        resp = self.kirim([("0", "0.5"), ("0.4", "0.7"), ("0.7", "1")])
        self.assertContains(resp, "tumpang tindih")

    def test_harus_menutup_0_sampai_1(self):
        self.assertContains(self.kirim([("0.1", "0.4"), ("0.4", "0.7"), ("0.7", "1")]), "dimulai dari R = 0")
        self.assertContains(self.kirim([("0", "0.4"), ("0.4", "0.7"), ("0.7", "0.9")]), "berakhir di R = 1")
