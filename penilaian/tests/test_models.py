from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from kriteria.models import Kriteria, LabelKelayakan, SkalaKriteria
from penilaian.models import Alternatif, HasilWP, Penilaian, WilayahRT


class PenilaianModelTest(TestCase):
    def setUp(self):
        self.rt = WilayahRT.objects.create(nomor_rt="01", nomor_rw="03")
        self.alt = Alternatif.objects.create(kode="D001", wilayah_rt=self.rt)
        self.c1 = Kriteria.objects.create(kode="C1", nama="Penghasilan", tipe=Kriteria.TIPE_COST, bobot=Decimal("30"))
        self.c2 = Kriteria.objects.create(kode="C2", nama="Tanggungan", tipe=Kriteria.TIPE_BENEFIT, bobot=Decimal("25"))
        self.s1 = SkalaKriteria.objects.create(kriteria=self.c1, nilai=2, keterangan="Rp1-2 jt")
        self.s2 = SkalaKriteria.objects.create(kriteria=self.c2, nilai=4, keterangan="4 orang")
        self.layak = LabelKelayakan.objects.create(nama="Layak", ambang_min_r=Decimal("0.67"), ambang_max_r=Decimal("1"))

    def test_wilayah_str(self):
        self.assertEqual(str(self.rt), "RT 01 / RW 03")
        self.assertEqual(str(WilayahRT(nomor_rt="02")), "RT 02")

    def test_satu_penilaian_per_alternatif_per_kriteria(self):
        Penilaian.objects.create(alternatif=self.alt, kriteria=self.c1, skala=self.s1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Penilaian.objects.create(alternatif=self.alt, kriteria=self.c1, skala=self.s1)

    def test_skala_harus_milik_kriteria_yang_sama(self):
        salah = Penilaian(alternatif=self.alt, kriteria=self.c1, skala=self.s2)
        with self.assertRaises(ValidationError):
            salah.full_clean()
        Penilaian(alternatif=self.alt, kriteria=self.c1, skala=self.s1).full_clean()

    def test_skala_yang_dipakai_tidak_bisa_dihapus(self):
        Penilaian.objects.create(alternatif=self.alt, kriteria=self.c1, skala=self.s1)
        with self.assertRaises(ProtectedError):
            self.s1.delete()

    def test_hasil_wp_satu_per_alternatif_dan_ikut_terhapus(self):
        HasilWP.objects.create(alternatif=self.alt, nilai_s=1.2, nilai_v=0.02, nilai_r=0.8, peringkat=1,
                               label=self.layak, dihitung_pada=timezone.now())
        with self.assertRaises(IntegrityError), transaction.atomic():
            HasilWP.objects.create(alternatif=self.alt, nilai_s=1, nilai_v=0, nilai_r=0, peringkat=2,
                                   label=self.layak, dihitung_pada=timezone.now())
        self.alt.delete()
        self.assertFalse(HasilWP.objects.exists())

    def test_label_narasumber_kosong_jika_label_dihapus(self):
        self.alt.label_narasumber = self.layak
        self.alt.save()
        self.layak.delete()
        self.alt.refresh_from_db()
        self.assertIsNone(self.alt.label_narasumber)
