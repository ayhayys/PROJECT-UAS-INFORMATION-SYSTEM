from django.urls import path

from . import views_alternatif as alternatif
from . import views_hasil as hasil
from . import views_impor as impor
from . import views_penilaian as penilaian

app_name = "penilaian"

urlpatterns = [
    path("alternatif/", alternatif.daftar, name="alternatif"),
    path("alternatif/tambah/", alternatif.tambah, name="alternatif_tambah"),
    path("alternatif/<int:pk>/ubah/", alternatif.ubah, name="alternatif_ubah"),
    path("alternatif/<int:pk>/hapus/", alternatif.hapus, name="alternatif_hapus"),
    path("alternatif/narasumber/", alternatif.narasumber, name="narasumber"),
    path("alternatif/impor/", impor.unggah, name="impor_unggah"),
    path("alternatif/impor/petakan/", impor.petakan, name="impor_petakan"),
    path("alternatif/impor/pratinjau/", impor.pratinjau, name="impor_pratinjau"),
    path("alternatif/impor/batal/", impor.batal, name="impor_batal"),
    path("nilai/<int:pk>/", penilaian.nilai, name="nilai"),
    path("hasil/", hasil.hasil, name="hasil"),
    path("hasil/hitung/", hasil.hitung, name="hitung"),
    path("hasil/pratinjau-ambang/", hasil.pratinjau_ambang, name="pratinjau_ambang"),
    path("hasil/<int:pk>/", hasil.detail, name="hasil_detail"),
]
