from django.contrib import admin

from .models import Alternatif, HasilWP, Penilaian, WilayahRT


@admin.register(WilayahRT)
class WilayahRTAdmin(admin.ModelAdmin):
    list_display = ("nomor_rt", "nomor_rw", "kelurahan")


class PenilaianInline(admin.TabularInline):
    model = Penilaian
    extra = 0


@admin.register(Alternatif)
class AlternatifAdmin(admin.ModelAdmin):
    list_display = ("kode", "wilayah_rt", "label_narasumber", "dibuat_pada")
    list_filter = ("wilayah_rt",)
    search_fields = ("kode",)
    inlines = [PenilaianInline]


@admin.register(HasilWP)
class HasilWPAdmin(admin.ModelAdmin):
    list_display = ("peringkat", "alternatif", "nilai_s", "nilai_v", "nilai_r", "label", "dihitung_pada")
    list_filter = ("label",)
