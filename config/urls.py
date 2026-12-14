from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from accounts.dashboard import dashboard
from kriteria.views_publik import beranda

# Tiap modul punya urls.py sendiri, jadi anggota tidak perlu mengubah file ini.
urlpatterns = [
    path("", beranda, name="home"),
    path("admin/", admin.site.urls),
    path("dashboard/", dashboard, name="dashboard"),
    path("akun/", include("accounts.urls")),
    path("kriteria/", include("kriteria.urls")),
    path("penilaian/", include("penilaian.urls")),
    path("prediksi/", include("prediksi.urls")),
    path("laporan/", include("laporan.urls")),
]

# Panduan UI untuk developer dan file unggahan, hanya dilayani Django saat DEBUG=True
if settings.DEBUG:
    urlpatterns.append(
        path("ui/", TemplateView.as_view(template_name="ui/panduan.html"), name="ui_panduan")
    )
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
