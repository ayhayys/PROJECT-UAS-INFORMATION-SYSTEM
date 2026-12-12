"""
Unit test rumus WP. Contoh dibuat dengan angka yang mudah dihitung tangan, supaya hasilnya bisa
dicocokkan dengan perhitungan manual tulis tangan.
"""
from django.test import SimpleTestCase

from penilaian import wp

# Contoh kecil: 2 kriteria, bobot sama (1 dan 1 -> w = 0,5 dan 0,5)
#   K1 benefit, K2 cost, skala keduanya 1..4
#   A = (4, 1) -> S = 4^0,5 x 1^-0,5 = 2
#   B = (1, 4) -> S = 1^0,5 x 4^-0,5 = 0,5
#   C = (1, 1) -> S = 1
#   jumlah S = 3,5 -> V = 2/3,5 ; 0,5/3,5 ; 1/3,5
#   S_min = 1^0,5 x 4^-0,5 = 0,5 ; S_max = 4^0,5 x 1^-0,5 = 2
#   R = (S - 0,5) / 1,5 -> A = 1 ; B = 0 ; C = 1/3
CONTOH = {
    "nilai": [[4, 1], [1, 4], [1, 1]],
    "bobot": [1, 1],
    "is_cost": [False, True],
    "skala_min": [1, 1],
    "skala_max": [4, 4],
}


class RumusWPTest(SimpleTestCase):
    def test_contoh_kecil_sesuai_hitungan_tangan(self):
        hasil = wp.hitung_wp(**CONTOH)
        self.assertEqual(hasil.bobot_normal, [0.5, 0.5])
        self.assertEqual(hasil.pangkat, [0.5, -0.5])
        for didapat, harap in zip(hasil.s, [2.0, 0.5, 1.0]):
            self.assertAlmostEqual(didapat, harap)
        for didapat, harap in zip(hasil.v, [2 / 3.5, 0.5 / 3.5, 1 / 3.5]):
            self.assertAlmostEqual(didapat, harap)
        self.assertAlmostEqual(hasil.s_min, 0.5)
        self.assertAlmostEqual(hasil.s_max, 2.0)
        for didapat, harap in zip(hasil.r, [1.0, 0.0, 1 / 3]):
            self.assertAlmostEqual(didapat, harap)
        self.assertEqual(hasil.peringkat, [1, 3, 2])

    def test_jumlah_v_sama_dengan_satu(self):
        self.assertAlmostEqual(sum(wp.hitung_wp(**CONTOH).v), 1.0)

    def test_bobot_tidak_harus_berjumlah_100(self):
        self.assertEqual(wp.normalisasi_bobot([30, 25, 20, 10, 15]), [0.30, 0.25, 0.20, 0.10, 0.15])
        self.assertEqual(wp.normalisasi_bobot([2, 2]), [0.5, 0.5])

    def test_cost_memakai_pangkat_negatif(self):
        self.assertEqual(wp.hitung_pangkat([0.3, 0.7], [True, False]), [-0.3, 0.7])
        # untuk cost, nilai lebih besar menghasilkan S lebih kecil
        self.assertLess(wp.vektor_s([5], [-0.3]), wp.vektor_s([1], [-0.3]))

    def test_r_tidak_berubah_saat_alternatif_lain_ditambah(self):
        sebelum = wp.hitung_wp(**CONTOH).r[2]
        tambah = dict(CONTOH, nilai=CONTOH["nilai"] + [[3, 2], [2, 3]])
        self.assertAlmostEqual(wp.hitung_wp(**tambah).r[2], sebelum)

    def test_keluarga_paling_rentan_r_1_dan_paling_mampu_r_0(self):
        # 5 kriteria usulan PRD: C1 cost, C2 benefit, C3 benefit, C4 benefit, C5 cost
        dasar = {"bobot": [30, 25, 20, 10, 15], "is_cost": [True, False, False, False, True],
                 "skala_min": [1, 1, 1, 1, 1], "skala_max": [5, 5, 5, 5, 5]}
        hasil = wp.hitung_wp(nilai=[[1, 5, 5, 5, 1], [5, 1, 1, 1, 5]], **dasar)
        self.assertAlmostEqual(hasil.r[0], 1.0)
        self.assertAlmostEqual(hasil.r[1], 0.0)

    def test_peringkat_nilai_sama(self):
        self.assertEqual(wp.peringkat([0.4, 0.2, 0.2, 0.1]), [1, 2, 2, 4])

    def test_input_tidak_valid_ditolak(self):
        with self.assertRaises(ValueError):
            wp.hitung_wp(nilai=[[0, 1]], bobot=[1, 1], is_cost=[False, True], skala_min=[1, 1], skala_max=[4, 4])
        with self.assertRaises(ValueError):
            wp.hitung_wp(nilai=[[1]], bobot=[1, 1], is_cost=[False, True], skala_min=[1, 1], skala_max=[4, 4])
        with self.assertRaises(ValueError):
            wp.normalisasi_bobot([0, 0])


class LabelTest(SimpleTestCase):
    AMBANG = [(0.0, 0.33, "Tidak Layak"), (0.33, 0.67, "Dipertimbangkan"), (0.67, 1.0, "Layak")]

    def test_batas_bawah_inklusif_atas_eksklusif(self):
        self.assertEqual(wp.label_untuk(0.0, self.AMBANG), "Tidak Layak")
        self.assertEqual(wp.label_untuk(0.3299, self.AMBANG), "Tidak Layak")
        self.assertEqual(wp.label_untuk(0.33, self.AMBANG), "Dipertimbangkan")
        self.assertEqual(wp.label_untuk(0.67, self.AMBANG), "Layak")
        self.assertEqual(wp.label_untuk(1.0, self.AMBANG), "Layak")  # 1 inklusif

    def test_tanpa_ambang_yang_cocok(self):
        self.assertIsNone(wp.label_untuk(0.5, [(0.0, 0.3, "A")]))
