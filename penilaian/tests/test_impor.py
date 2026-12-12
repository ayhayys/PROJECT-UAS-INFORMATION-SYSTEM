from decimal import Decimal
from io import StringIO
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.peran import PENILAI
from kriteria.models import Kriteria
from penilaian import impor
from penilaian.models import Alternatif, Penilaian, WilayahRT

CSV_CONTOH = (
    "kode,rt,penghasilan_rp,tanggungan,kondisi_rumah,pekerjaan_kk,aset\n"
    "D001,RT 01,3500000,4,Semi permanen,Usaha kecil,Tidak punya\n"
    "D002,RT 02,850000,5,Permanen,Karyawan kontrak,Motor saja\n"
    "D003,RT 01,1000000,7,Tidak layak,Serabutan/buruh harian,Tidak punya\n"
    "D004,RT 01,abc,3,Permanen,Pekerjaan tetap,Motor saja\n"
)


def skala(nilai, keterangan, bawah=None, atas=None):
    return SimpleNamespace(nilai=nilai, keterangan=keterangan,
                           batas_bawah=None if bawah is None else Decimal(bawah),
                           batas_atas=None if atas is None else Decimal(atas))


PENGHASILAN = [skala(1, "<1jt", 0, 1_000_000), skala(2, "1-2jt", 1_000_000, 2_000_000), skala(5, ">=4jt", 4_000_000)]
KONDISI = [skala(1, "Permanen"), skala(3, "Semi permanen"), skala(5, "Tidak layak (lantai tanah, dinding bambu)")]


class FungsiImporTest(SimpleTestCase):
    def test_konversi_angka_batas_bawah_inklusif(self):
        self.assertEqual(impor.konversi_nilai("999999", PENGHASILAN)[0].nilai, 1)
        self.assertEqual(impor.konversi_nilai("1000000", PENGHASILAN)[0].nilai, 2)  # tepat 1 jt -> rentang 1-2 jt
        self.assertEqual(impor.konversi_nilai("Rp9.000.000", PENGHASILAN)[0].nilai, 5)  # batas atas terbuka

    def test_konversi_angka_gagal(self):
        self.assertIsNone(impor.konversi_nilai("abc", PENGHASILAN)[0])
        self.assertIsNone(impor.konversi_nilai("2500000", PENGHASILAN)[0])  # tidak ada rentang 2-4 jt di contoh
        self.assertEqual(impor.konversi_nilai("", PENGHASILAN)[1], "kosong")

    def test_konversi_kategori_mencocokkan_awal_keterangan(self):
        self.assertEqual(impor.konversi_nilai("semi permanen", KONDISI)[0].nilai, 3)
        self.assertEqual(impor.konversi_nilai("Tidak layak", KONDISI)[0].nilai, 5)
        self.assertEqual(impor.konversi_nilai("3", KONDISI)[0].nilai, 3)
        self.assertIsNone(impor.konversi_nilai("Mewah", KONDISI)[0])

    def test_parse_angka_format_indonesia(self):
        self.assertEqual(impor.parse_angka("3.500.000"), Decimal("3500000"))
        self.assertEqual(impor.parse_angka("Rp 1.250.000,50"), Decimal("1250000.50"))
        self.assertEqual(impor.parse_angka("1.5"), Decimal("1.5"))

    def test_nomor_rt_dan_tebak_kolom(self):
        self.assertEqual(impor.nomor_rt("RT 1"), "01")
        header = ["kode", "rt", "penghasilan_rp", "kondisi_rumah", "aset"]
        self.assertEqual(impor.tebak_kolom(header, "Kondisi rumah (lantai, dinding, atap)"), "kondisi_rumah")
        self.assertEqual(impor.tebak_kolom(header, "Kepemilikan aset"), "aset")
        self.assertEqual(impor.tebak_kolom_khusus(header, {"kode"}), "kode")

    def test_baca_csv_titik_koma_dan_error(self):
        header, baris = impor.baca_csv("kode;rt\nA1;RT 01\n".encode())
        self.assertEqual(header, ["kode", "rt"])
        self.assertEqual(baris[0]["kode"], "A1")
        with self.assertRaises(impor.GagalBaca):
            impor.baca_csv(b"")


class AlurImporTest(TestCase):
    def setUp(self):
        call_command("seed_awal", stdout=StringIO())
        user = get_user_model().objects.create_user(username="pen", password="uji-sandi-123")
        user.groups.set(Group.objects.filter(name=PENILAI))
        self.client.force_login(user)

    def unggah(self, isi=CSV_CONTOH):
        return self.client.post(reverse("penilaian:impor_unggah"),
                                {"berkas": SimpleUploadedFile("data.csv", isi.encode(), content_type="text/csv")})

    def test_alur_lengkap_dengan_tebakan_kolom(self):
        self.assertRedirects(self.unggah(), reverse("penilaian:impor_petakan"), fetch_redirect_response=False)

        resp = self.client.get(reverse("penilaian:impor_petakan"))
        tebakan = resp.context["tebakan"]
        self.assertEqual((tebakan["kode"], tebakan["rt"]), ("kode", "rt"))
        kolom = {k.kode: tebakan["kriteria"][str(k.pk)] for k in Kriteria.objects.aktif()}
        self.assertEqual(kolom, {"C1": "penghasilan_rp", "C2": "tanggungan", "C3": "kondisi_rumah",
                                 "C4": "pekerjaan_kk", "C5": "aset"})

        post = {"kolom_kode": "kode", "kolom_rt": "rt"}
        post.update({f"kolom_{k.pk}": kolom[k.kode] for k in Kriteria.objects.aktif()})
        self.assertRedirects(self.client.post(reverse("penilaian:impor_petakan"), post),
                             reverse("penilaian:impor_pratinjau"), fetch_redirect_response=False)

        resp = self.client.get(reverse("penilaian:impor_pratinjau"))
        self.assertEqual((resp.context["jumlah_valid"], resp.context["jumlah_error"]), (3, 1))  # D004 penghasilan "abc"

        resp = self.client.post(reverse("penilaian:impor_pratinjau"), follow=True)
        self.assertContains(resp, "3 keluarga berhasil diimport")
        self.assertEqual(Alternatif.objects.count(), 3)
        self.assertEqual(Penilaian.objects.count(), 15)
        d003 = Alternatif.objects.get(kode="D003")
        self.assertEqual(d003.wilayah_rt.nomor_rt, "01")
        nilai = {p.kriteria.kode: p.skala.nilai for p in d003.penilaian.select_related("kriteria", "skala")}
        self.assertEqual(nilai, {"C1": 2, "C2": 5, "C3": 5, "C4": 4, "C5": 1})  # 1 jt pas -> skala 2; 7 orang -> 5

    def test_import_ulang_memperbarui_bukan_menggandakan(self):
        for _ in range(2):
            self.unggah()
            post = {"kolom_kode": "kode", "kolom_rt": "rt"}
            tebakan = self.client.get(reverse("penilaian:impor_petakan")).context["tebakan"]
            post.update({f"kolom_{pk}": kol for pk, kol in tebakan["kriteria"].items()})
            self.client.post(reverse("penilaian:impor_petakan"), post)
            self.client.post(reverse("penilaian:impor_pratinjau"))
        self.assertEqual(Alternatif.objects.count(), 3)
        self.assertEqual(Penilaian.objects.count(), 15)

    def test_file_bukan_csv_ditolak(self):
        resp = self.client.post(reverse("penilaian:impor_unggah"),
                                {"berkas": SimpleUploadedFile("data.xlsx", b"x")}, follow=True)
        self.assertContains(resp, "berformat .csv")

    def test_pratinjau_tanpa_unggah_diarahkan_ke_awal(self):
        self.assertRedirects(self.client.get(reverse("penilaian:impor_pratinjau")),
                             reverse("penilaian:impor_unggah"), fetch_redirect_response=False)


class KosongkanAlternatifTest(TestCase):
    def test_wajib_konfirmasi_lalu_menghapus(self):
        call_command("seed_awal", stdout=StringIO())
        rt = WilayahRT.objects.create(nomor_rt="01")
        alt = Alternatif.objects.create(kode="D001", wilayah_rt=rt)
        c1 = Kriteria.objects.get(kode="C1")
        Penilaian.objects.create(alternatif=alt, kriteria=c1, skala=c1.skala.first())
        with self.assertRaises(CommandError):
            call_command("kosongkan_alternatif", stdout=StringIO())
        self.assertEqual(Alternatif.objects.count(), 1)
        call_command("kosongkan_alternatif", "--ya", stdout=StringIO())
        self.assertEqual((Alternatif.objects.count(), Penilaian.objects.count(), WilayahRT.objects.count()), (0, 0, 0))
        self.assertEqual(Kriteria.objects.count(), 5)  # kriteria tidak tersentuh
