from pathlib import Path

from django.conf import settings
from django.db.models import Max
from django.shortcuts import render

from accounts.dashboard import sebaran_label
from penilaian.models import HasilWP

from .models import Kriteria, LabelKelayakan

# Foto hero opsional: taruh foto lingkungan RT (tanpa wajah warga) di static/img/hero.jpg
FOTO_HERO = Path(settings.BASE_DIR) / "static" / "img" / "hero.jpg"

# Tanya jawab di beranda (pertanyaan, jawaban)
FAQ = [
    ("Apakah hasil Cek Kelayakan sama dengan keputusan resmi?",
     "Tidak. Hasil cek adalah perkiraan dari pola penilaian sebelumnya. Penerima bantuan tetap ditetapkan oleh pengurus RT "
     "setelah keluarga dinilai secara resmi."),
    ("Siapa yang menilai keluarga?",
     "Pengurus RT atau penilai yang ditunjuk. Mereka memilih kondisi keluarga dari pilihan yang sama untuk semua keluarga."),
    ("Bagaimana jika kondisi keluarga saya berubah?",
     "Sampaikan ke pengurus RT. Penilaian keluarga bisa diperbarui kapan saja, lalu peringkat dihitung ulang."),
    ("Bagaimana jika saya keberatan dengan hasilnya?",
     "Ajukan ke pengurus RT. Setiap peringkat punya rincian perhitungan, sehingga pengurus bisa menunjukkan kondisi mana "
     "yang memengaruhi hasil dan memeriksa ulang jika ada data yang keliru."),
    ("Mengapa tingkat kepentingan tiap kriteria tidak ditampilkan?",
     "Supaya warga menjawab sesuai keadaan sebenarnya, bukan menyesuaikan jawaban agar hasilnya terlihat lebih layak."),
    ("Seberapa sering data diperbarui?",
     "Setiap kali ada pendataan atau perubahan kondisi keluarga. Pengurus menghitung ulang peringkat setelah data berubah."),
]


def beranda(request):
    """Halaman depan publik: hero, kartu kriteria aktif (tanpa bobot), ringkasan hasil, arti label, alur, FAQ.

    Ringkasan hasil hanya berupa jumlah per label: tanpa kode, nama, skor, atau peringkat keluarga.
    """
    return render(request, "home.html", {
        "ringkasan": sebaran_label(),
        "ringkasan_pada": HasilWP.objects.aggregate(t=Max("dihitung_pada"))["t"],
        "kriteria": Kriteria.objects.aktif().prefetch_related("skala"),
        "labels": LabelKelayakan.objects.order_by("-ambang_min_r"),
        "ada_foto_hero": FOTO_HERO.exists(),
        "faq": FAQ,
    })
