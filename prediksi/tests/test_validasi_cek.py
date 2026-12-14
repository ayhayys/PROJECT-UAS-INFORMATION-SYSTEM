from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse

from accounts.peran import ADMIN, PENILAI
from kriteria.models import Kriteria, LabelKelayakan, SkalaKriteria
from penilaian.models import Alternatif, HasilWP
from prediksi import layanan_prediksi, pelatihan
from prediksi.models import ModelPrediksi
from prediksi.tests.test_pelatihan import FolderModelSementara, isi_data_contoh


def buat_user(username, *peran):
    user = get_user_model().objects.create_user(username=username, password="uji-sandi-123")
    user.groups.set(Group.objects.filter(name__in=peran))
    return user


class LayananPrediksiTest(FolderModelSementara):
    def setUp(self):
        super().setUp()
        isi_data_contoh()

    def test_tanpa_model_aktif(self):
        with self.assertRaisesMessage(layanan_prediksi.ModelTidakSiap, "Belum ada model aktif"):
            layanan_prediksi.muat_model()

    def test_prediksi_dengan_model_aktif(self):
        pelatihan.latih("dt", "0.30", 1)
        _, berkas = layanan_prediksi.muat_model()
        label = layanan_prediksi.prediksi_satu(berkas, [1, 5, 5, 5, 1])
        self.assertIsInstance(label, LabelKelayakan)

    def test_kriteria_berubah_minta_latih_ulang(self):
        pelatihan.latih("dt", "0.30", 1)
        Kriteria.objects.create(kode="C6", nama="Baru", tipe=Kriteria.TIPE_BENEFIT, bobot=Decimal("5"), urutan=6)
        with self.assertRaisesMessage(layanan_prediksi.ModelTidakSiap, "latih ulang"):
            layanan_prediksi.muat_model()


class ValidasiNarasumberTest(FolderModelSementara):
    def setUp(self):
        super().setUp()
        isi_data_contoh()
        self.client.force_login(buat_user("adm", ADMIN))
        # Narasumber menilai 12 keluarga: 11 sama dengan label WP, 1 berbeda
        hasil = list(HasilWP.objects.select_related("alternatif").order_by("alternatif__kode")[:12])
        labels = list(LabelKelayakan.objects.all())
        for i, h in enumerate(hasil):
            label = h.label if i else next(lbl for lbl in labels if lbl.pk != h.label_id)
            Alternatif.objects.filter(pk=h.alternatif_id).update(label_narasumber=label)

    def test_hanya_admin(self):
        self.client.force_login(buat_user("pen", PENILAI))
        self.assertEqual(self.client.get(reverse("prediksi:validasi")).status_code, 403)

    def test_kecocokan_wp_tanpa_model(self):
        resp = self.client.get(reverse("prediksi:validasi"))
        self.assertEqual(resp.context["total"], 12)
        self.assertEqual(resp.context["cocok_wp"], 11)
        self.assertEqual(resp.context["persen_wp"], 91.7)
        self.assertIsNone(resp.context["persen_model"])
        self.assertContains(resp, "Belum ada model aktif")

    def test_kecocokan_model(self):
        pelatihan.latih("mlp", "0.30", 42)
        resp = self.client.get(reverse("prediksi:validasi"))
        self.assertIsNotNone(resp.context["persen_model"])
        self.assertTrue(all(b["prediksi"] is not None for b in resp.context["baris"]))
        self.assertNotContains(resp, "Baru 12 keluarga")  # sudah >= 10

    def test_peringatan_kurang_dari_10(self):
        ids =list(Alternatif.objects.filter(label_narasumber__isnull=False).values_list("pk", flat=True)[5:])
        Alternatif.objects.filter(pk__in=ids).update(label_narasumber=None)
        self.assertContains(self.client.get(reverse("prediksi:validasi")), "Baru 5 keluarga")


class ModePenggunaTest(FolderModelSementara):
    def setUp(self):
        super().setUp()
        isi_data_contoh()

    def isian(self, nilai_per_kode):
        return {f"kriteria_{k.pk}": SkalaKriteria.objects.get(kriteria=k, nilai=nilai_per_kode[k.kode]).pk
                for k in Kriteria.objects.aktif()}

    def test_publik_tanpa_login_dan_tanpa_bobot(self):
        pelatihan.latih("dt", "0.30", 1)
        resp = self.client.get(reverse("prediksi:cek"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Penghasilan keluarga per bulan")
        self.assertNotContains(resp, "Bobot")
        self.assertNotContains(resp, "30.00")

    def test_belum_ada_model(self):
        self.assertContains(self.client.get(reverse("prediksi:cek")), "belum tersedia")

    def test_hasil_prediksi(self):
        pelatihan.latih("dt", "0.30", 1)
        resp = self.client.post(reverse("prediksi:cek"), self.isian({"C1": 1, "C2": 5, "C3": 5, "C4": 5, "C5": 1}))
        self.assertIsInstance(resp.context["hasil"], LabelKelayakan)
        self.assertContains(resp, "Perkiraan hasil")
        self.assertContains(resp, "bukan keputusan resmi")

    def test_isian_tidak_lengkap(self):
        pelatihan.latih("dt", "0.30", 1)
        isian = self.isian({"C1": 1, "C2": 5, "C3": 5, "C4": 5, "C5": 1})
        isian.pop(next(iter(isian)))
        resp = self.client.post(reverse("prediksi:cek"), isian)
        self.assertIsNone(resp.context["hasil"])
        self.assertContains(resp, "Mohon pilih kondisi")

    def test_kriteria_berubah_fitur_ditutup(self):
        pelatihan.latih("dt", "0.30", 1)
        Kriteria.objects.filter(kode="C5").update(aktif=False)
        self.assertContains(self.client.get(reverse("prediksi:cek")), "belum tersedia")

    def test_tombol_beranda_mengarah_ke_cek(self):
        self.assertContains(self.client.get(reverse("home")), reverse("prediksi:cek"))
        self.assertTrue(ModelPrediksi.objects.count() == 0)
