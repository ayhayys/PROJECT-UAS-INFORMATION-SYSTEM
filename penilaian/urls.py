from django.urls import path

from . import views_alternatif as alternatif

app_name = "penilaian"

urlpatterns = [
    path("alternatif/", alternatif.daftar, name="alternatif"),
    path("alternatif/tambah/", alternatif.tambah, name="alternatif_tambah"),
    path("alternatif/<int:pk>/ubah/", alternatif.ubah, name="alternatif_ubah"),
    path("alternatif/<int:pk>/hapus/", alternatif.hapus, name="alternatif_hapus"),
]
