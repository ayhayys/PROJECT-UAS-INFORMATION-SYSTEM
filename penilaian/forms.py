from django import forms

from accounts.forms import GayaFormMixin
from kriteria.models import LabelKelayakan

from .models import Alternatif, WilayahRT


class AlternatifForm(GayaFormMixin, forms.ModelForm):
    """Data keluarga. Wilayah RT diisi sebagai teks; dibuat otomatis jika belum ada."""

    nomor_rt = forms.CharField(label="Nomor RT", max_length=5, help_text="Contoh: 01")
    nomor_rw = forms.CharField(label="Nomor RW", max_length=5, required=False)
    kelurahan = forms.CharField(label="Kelurahan/desa", max_length=100, required=False)

    class Meta:
        model = Alternatif
        fields = ["kode", "nama", "label_narasumber"]
        labels = {"kode": "Kode keluarga", "nama": "Nama kepala keluarga", "label_narasumber": "Keputusan manual narasumber"}
        help_texts = {
            "kode": "Kode singkat, misalnya W001. Dipakai sebagai pengenal di seluruh sistem.",
            "nama": "Opsional. Isi hanya jika warga sudah mengizinkan namanya dipakai. Jangan isi NIK atau alamat.",
            "label_narasumber": "Opsional. Diisi untuk keluarga yang dinilai manual oleh RT (untuk validasi model).",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["label_narasumber"].queryset = LabelKelayakan.objects.order_by("urutan")
        self.fields["label_narasumber"].empty_label = "Belum dinilai narasumber"
        wilayah = self.instance.wilayah_rt if self.instance.pk else None
        if wilayah:
            self.fields["nomor_rt"].initial = wilayah.nomor_rt
            self.fields["nomor_rw"].initial = wilayah.nomor_rw
            self.fields["kelurahan"].initial = wilayah.kelurahan
        self.order_fields(["kode", "nama", "nomor_rt", "nomor_rw", "kelurahan", "label_narasumber"])
        self.terapkan_gaya()

    def clean_kode(self):
        return self.cleaned_data["kode"].strip().upper()

    def clean_nama(self):
        return " ".join(self.cleaned_data["nama"].split())

    def save(self, commit=True):
        alternatif = super().save(commit=False)
        alternatif.wilayah_rt, _ = WilayahRT.objects.get_or_create(
            nomor_rt=self.cleaned_data["nomor_rt"].strip(),
            nomor_rw=self.cleaned_data["nomor_rw"].strip(),
            kelurahan=self.cleaned_data["kelurahan"].strip(),
        )
        if commit:
            alternatif.save()
        return alternatif
