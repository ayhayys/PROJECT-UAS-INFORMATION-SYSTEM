from django.urls import path

from . import views

app_name = "laporan"

urlpatterns = [
    path("", views.index, name="index"),
    path("excel/", views.excel, name="excel"),
    path("pdf/", views.pdf, name="pdf"),
]
