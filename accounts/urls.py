from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("masuk/", views.MasukView.as_view(), name="login"),
    path("keluar/", views.KeluarView.as_view(), name="logout"),
    path("sandi/", views.sandi_saya, name="sandi_saya"),
    path("pengguna/", views.pengguna_daftar, name="pengguna_daftar"),
    path("pengguna/tambah/", views.pengguna_tambah, name="pengguna_tambah"),
    path("pengguna/<int:pk>/ubah/", views.pengguna_ubah, name="pengguna_ubah"),
    path("pengguna/<int:pk>/sandi/", views.pengguna_sandi, name="pengguna_sandi"),
]
