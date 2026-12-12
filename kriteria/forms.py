from django import forms

from accounts.forms import GayaFormMixin

from .models import Kriteria


class KriteriaForm(GayaFormMixin, forms.ModelForm):
    class Meta:
        model = Kriteria
        fields = ["kode", "nama", "tipe", "bobot", "urutan", "aktif"]
        labels = {
            "kode": "Kode",
            "nama": "Nama kriteria",
            "tipe": "Tipe",
            "bobot": "Bobot",
            "urutan": "Urutan",
            "aktif": "Dipakai dalam penilaian",
        }
        help_texts = {
            "urutan": "Urutan tampil di form penilaian dan urutan fitur model prediksi.",
            "aktif": "Kriteria nonaktif tidak dihitung di WP dan tidak muncul di form penilaian.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.terapkan_gaya()

    def clean_kode(self):
        return self.cleaned_data["kode"].strip().upper()
