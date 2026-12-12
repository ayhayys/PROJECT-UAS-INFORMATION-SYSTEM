from pathlib import Path

from django.conf import settings
from django.shortcuts import render

from .models import Kriteria

# Foto hero opsional: taruh foto lingkungan RT (tanpa wajah warga) di static/img/hero.jpg
FOTO_HERO = Path(settings.BASE_DIR) / "static" / "img" / "hero.jpg"


def beranda(request):
    """Halaman depan publik: hero + carousel kartu kriteria aktif (tanpa bobot)."""
    return render(request, "home.html", {
        "kriteria": Kriteria.objects.aktif().prefetch_related("skala"),
        "ada_foto_hero": FOTO_HERO.exists(),
    })
