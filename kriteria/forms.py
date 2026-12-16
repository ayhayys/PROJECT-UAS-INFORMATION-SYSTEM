from django import forms

from accounts.forms import GayaFormMixin

from .models import Kriteria, LabelKelayakan, SkalaKriteria


UKURAN_GAMBAR_MAKS = 2 * 1024 * 1024


class KriteriaForm(GayaFormMixin, forms.ModelForm):
    hapus_gambar = forms.BooleanField(label="Hapus gambar sekarang", required=False)

    class Meta:
        model = Kriteria
        fields = ["kode", "nama", "tipe", "bobot", "urutan", "aktif", "gambar"]
        widgets = {"gambar": forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"})}
        labels = {
            "kode": "Kode",
            "nama": "Nama kriteria",
            "tipe": "Tipe",
            "bobot": "Bobot",
            "urutan": "Urutan",
            "aktif": "Dipakai dalam penilaian",
            "gambar": "Gambar kartu beranda",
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

    def clean_gambar(self):
        gambar = self.cleaned_data.get("gambar")
        berkas_baru = gambar and gambar is not self.initial.get("gambar")
        if berkas_baru:
            if gambar.size > UKURAN_GAMBAR_MAKS:
                raise forms.ValidationError("Ukuran gambar maksimal 2 MB.")
            if not (getattr(gambar, "content_type", "") or "").startswith("image/"):
                raise forms.ValidationError("File harus berupa gambar (JPG, PNG, atau WEBP).")
        return gambar

    def save(self, commit=True):
        """Ganti atau hapus gambar: file lama ikut dihapus dari folder media."""
        lama = Kriteria.objects.filter(pk=self.instance.pk).values_list("gambar", flat=True).first() if self.instance.pk else ""
        kriteria = super().save(commit=False)
        if self.cleaned_data.get("hapus_gambar") and "gambar" not in self.files:
            kriteria.gambar = ""
        if commit:
            kriteria.save()
            if lama and lama != kriteria.gambar.name:
                kriteria.gambar.storage.delete(lama)
        return kriteria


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
