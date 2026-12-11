from decimal import Decimal
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from kriteria.models import Kriteria, LabelKelayakan, SkalaKriteria


def buat_kriteria(**kwargs):
    data = {"kode": "C1", "nama": "Penghasilan", "tipe": Kriteria.TIPE_COST, "bobot": Decimal("30")}
    data.update(kwargs)
    return Kriteria.objects.create(**data)


class KriteriaTest(TestCase):
    def test_aktif_hanya_kriteria_aktif_terurut(self):
        buat_kriteria(kode="C2", urutan=2)
        buat_kriteria(kode="C1", urutan=1)
        buat_kriteria(kode="C9", urutan=3, aktif=False)
        self.assertEqual([k.kode for k in Kriteria.objects.aktif()], ["C1", "C2"])

    def test_is_cost(self):
        self.assertTrue(buat_kriteria(tipe=Kriteria.TIPE_COST).is_cost)
        self.assertFalse(buat_kriteria(kode="C2", tipe=Kriteria.TIPE_BENEFIT).is_cost)

    def test_bobot_harus_positif(self):
        with self.assertRaises(ValidationError):
            Kriteria(kode="C1", nama="X", tipe=Kriteria.TIPE_BENEFIT, bobot=Decimal("0")).full_clean()


class SkalaKriteriaTest(TestCase):
    def setUp(self):
        self.kriteria = buat_kriteria()

    def test_nilai_unik_per_kriteria(self):
        SkalaKriteria.objects.create(kriteria=self.kriteria, nilai=1, keterangan="A")
        with self.assertRaises(IntegrityError), transaction.atomic():
            SkalaKriteria.objects.create(kriteria=self.kriteria, nilai=1, keterangan="B")

    def test_batas_atas_harus_lebih_besar(self):
        skala = SkalaKriteria(kriteria=self.kriteria, nilai=1, keterangan="A",
                              batas_bawah=Decimal("2000000"), batas_atas=Decimal("1000000"))
        with self.assertRaises(ValidationError):
            skala.full_clean()

    def test_nilai_di_luar_1_sampai_5_ditolak(self):
        with self.assertRaises(ValidationError):
            SkalaKriteria(kriteria=self.kriteria, nilai=6, keterangan="A").full_clean()


class LabelKelayakanTest(TestCase):
    def test_ambang_atas_harus_lebih_besar(self):
        label = LabelKelayakan(nama="X", ambang_min_r=Decimal("0.5"), ambang_max_r=Decimal("0.4"))
        with self.assertRaises(ValidationError):
            label.full_clean()

    def test_badge_class_mengikuti_posisi_ambang(self):
        self.assertEqual(LabelKelayakan(nama="A", ambang_min_r=Decimal("0.67"), ambang_max_r=Decimal("1")).badge_class, "badge-layak")
        self.assertEqual(LabelKelayakan(nama="B", ambang_min_r=Decimal("0.33"), ambang_max_r=Decimal("0.67")).badge_class, "badge-pertimbangan")
        self.assertEqual(LabelKelayakan(nama="C", ambang_min_r=Decimal("0"), ambang_max_r=Decimal("0.33")).badge_class, "badge-tidak-layak")


class SeedAwalTest(TestCase):
    def test_seed_membuat_data_usulan_prd(self):
        call_command("seed_awal", stdout=StringIO())
        self.assertEqual(Kriteria.objects.count(), 5)
        self.assertEqual(LabelKelayakan.objects.count(), 3)
        c1 = Kriteria.objects.get(kode="C1")
        self.assertTrue(c1.is_cost)
        self.assertEqual(c1.bobot, Decimal("30"))
        self.assertEqual(c1.skala.count(), 5)
        self.assertEqual(Kriteria.objects.get(kode="C3").skala.count(), 3)

    def test_seed_tidak_menimpa_perubahan_tanpa_opsi_timpa(self):
        devnull = StringIO()
        call_command("seed_awal", stdout=devnull)
        Kriteria.objects.filter(kode="C1").update(bobot=Decimal("40"))
        call_command("seed_awal", stdout=devnull)
        self.assertEqual(Kriteria.objects.get(kode="C1").bobot, Decimal("40"))
        self.assertEqual(Kriteria.objects.count(), 5)

        call_command("seed_awal", "--timpa", stdout=devnull)
        self.assertEqual(Kriteria.objects.get(kode="C1").bobot, Decimal("30"))
