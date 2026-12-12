from django import forms

from accounts.forms import GayaFormMixin

from .models import Kriteria, LabelKelayakan, SkalaKriteria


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


# --- Skala per kriteria ------------------------------------------------------------------
class SkalaForm(GayaFormMixin, forms.ModelForm):
    class Meta:
        model = SkalaKriteria
        fields = ["nilai", "keterangan", "batas_bawah", "batas_atas"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.terapkan_gaya()


class BaseSkalaFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        for form in self.forms:
            if not self.can_delete or not self._should_delete_form(form) or not form.instance.pk:
                continue
            jumlah = form.instance.penilaian.count()
            if jumlah:
                raise forms.ValidationError(
                    f"Skala nilai {form.instance.nilai} sudah dipakai di {jumlah} penilaian, jadi tidak bisa dihapus. "
                    "Ubah keterangannya saja."
                )


SkalaFormSet = forms.inlineformset_factory(
    Kriteria, SkalaKriteria,
    form=SkalaForm, formset=BaseSkalaFormSet,
    extra=1, can_delete=True, max_num=5, validate_max=True,
)


# --- Ambang label ------------------------------------------------------------------------
class LabelForm(GayaFormMixin, forms.ModelForm):
    class Meta:
        model = LabelKelayakan
        fields = ["nama", "ambang_min_r", "ambang_max_r"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.terapkan_gaya()


class BaseLabelFormSet(forms.BaseModelFormSet):
    def clean(self):
        super().clean()
        if any(form.errors for form in self.forms):
            return
        rentang = sorted(
            (form.cleaned_data["ambang_min_r"], form.cleaned_data["ambang_max_r"], form.cleaned_data["nama"])
            for form in self.forms
        )
        if not rentang:
            return
        if rentang[0][0] != 0:
            raise forms.ValidationError("Label terendah harus dimulai dari R = 0.")
        if rentang[-1][1] != 1:
            raise forms.ValidationError("Label tertinggi harus berakhir di R = 1.")
        for (_, maks, nama), (berikut_min, _, berikut_nama) in zip(rentang, rentang[1:]):
            if maks < berikut_min:
                raise forms.ValidationError(f"Ada celah antara {nama} (sampai {maks}) dan {berikut_nama} (mulai {berikut_min}).")
            if maks > berikut_min:
                raise forms.ValidationError(f"{nama} (sampai {maks}) tumpang tindih dengan {berikut_nama} (mulai {berikut_min}).")


LabelFormSet = forms.modelformset_factory(
    LabelKelayakan, form=LabelForm, formset=BaseLabelFormSet, extra=0, can_delete=False,
)
