from django.contrib import admin

from .models import Kriteria, LabelKelayakan, SkalaKriteria


class SkalaInline(admin.TabularInline):
    model = SkalaKriteria
    extra = 0


@admin.register(Kriteria)
class KriteriaAdmin(admin.ModelAdmin):
    list_display = ("kode", "nama", "tipe", "bobot", "urutan", "aktif")
    list_filter = ("tipe", "aktif")
    inlines = [SkalaInline]


@admin.register(LabelKelayakan)
class LabelKelayakanAdmin(admin.ModelAdmin):
    list_display = ("nama", "ambang_min_r", "ambang_max_r", "urutan")
