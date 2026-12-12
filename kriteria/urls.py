from django.urls import path

from . import views

app_name = "kriteria"

urlpatterns = [
    path("", views.daftar, name="daftar"),
    path("tambah/", views.tambah, name="tambah"),
    path("<int:pk>/ubah/", views.ubah, name="ubah"),
    path("<int:pk>/hapus/", views.hapus, name="hapus"),
    path("<int:pk>/skala/", views.skala, name="skala"),
    path("label/", views.label, name="label"),
]
