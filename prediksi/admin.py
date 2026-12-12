from django.contrib import admin

from .models import MetrikKelas, ModelPrediksi


class MetrikInline(admin.TabularInline):
    model = MetrikKelas
    extra = 0


@admin.register(ModelPrediksi)
class ModelPrediksiAdmin(admin.ModelAdmin):
    list_display = ("__str__", "akurasi", "aktif", "dilatih_pada")
    list_filter = ("algoritma", "aktif")
    inlines = [MetrikInline]
