from django.urls import path

from . import views

app_name = "prediksi"

urlpatterns = [
    path("model/", views.daftar, name="model"),
    path("model/latih/", views.latih, name="latih"),
    path("model/hapus-tidak-aktif/", views.hapus_tidak_aktif, name="hapus_tidak_aktif"),
    path("model/<int:pk>/", views.detail, name="model_detail"),
    path("model/<int:pk>/aktifkan/", views.aktifkan, name="aktifkan"),
    path("model/<int:pk>/hapus/", views.hapus, name="hapus"),
    path("validasi/", views.validasi, name="validasi"),
    path("cek/", views.cek, name="cek"),
]
