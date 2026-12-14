from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, SetPasswordForm
from django.contrib.auth.models import Group

from .peran import SEMUA_PERAN


class GayaFormMixin:
    """Beri class form-input ke semua widget teks/pilihan (checkbox dibiarkan)."""

    def terapkan_gaya(self):
        for field in self.fields.values():
            if not isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault("class", "form-input")


class LoginForm(GayaFormMixin, AuthenticationForm):
    """Form login bawaan Django dengan label Bahasa Indonesia dan gaya form-input."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Nama pengguna atau kata sandi salah. Perhatikan huruf besar/kecil.",
        "inactive": "Akun ini sedang dinonaktifkan. Hubungi Admin.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nama pengguna"
        self.fields["password"].label = "Kata sandi"
        self.terapkan_gaya()
        self.fields["username"].widget.attrs["autofocus"] = True


class PeranField(forms.ModelChoiceField):
    """Pilihan satu peran (grup) per pengguna."""

    def __init__(self, **kwargs):
        super().__init__(
            queryset=Group.objects.filter(name__in=SEMUA_PERAN).order_by("name"),
            label="Peran",
            empty_label=None,
            help_text="Admin: akses penuh. Penilai: data keluarga & penilaian. Pimpinan: melihat hasil & laporan.",
            **kwargs,
        )


class PenggunaUbahForm(GayaFormMixin, forms.ModelForm):
    peran = PeranField()

    class Meta:
        model = get_user_model()
        fields = ["first_name", "username", "is_active"]
        labels = {
            "first_name": "Nama tampilan",
            "username": "Nama pengguna",
            "is_active": "Akun aktif",
        }
        help_texts = {
            "username": "Dipakai untuk masuk. Huruf, angka, dan @ . + - _ saja.",
            "is_active": "Akun nonaktif tidak bisa masuk, tetapi riwayat penilaiannya tetap tersimpan.",
        }

    def __init__(self, *args, pengguna_login=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.pengguna_login = pengguna_login
        self.fields["first_name"].required = True
        if self.instance.pk:
            self.fields["peran"].initial = self.instance.groups.filter(name__in=SEMUA_PERAN).first()
        self.terapkan_gaya()

    def clean(self):
        data = super().clean()
        # Cegah Admin mengunci dirinya sendiri
        if self.pengguna_login and self.instance.pk == self.pengguna_login.pk:
            if data.get("is_active") is False:
                self.add_error("is_active", "Anda tidak bisa menonaktifkan akun sendiri.")
            peran = data.get("peran")
            if peran and peran.name != "Admin":
                self.add_error("peran", "Anda tidak bisa melepas peran Admin dari akun sendiri.")
        return data

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            self.simpan_peran(user)
        return user

    def simpan_peran(self, user):
        peran = self.cleaned_data["peran"]
        user.groups.set([peran])
        user.is_staff = peran.name == "Admin"
        user.save(update_fields=["is_staff"])


class PenggunaTambahForm(PenggunaUbahForm):
    password1 = forms.CharField(label="Kata sandi", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Ulangi kata sandi", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    class Meta(PenggunaUbahForm.Meta):
        fields = ["first_name", "username"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].help_text = password_validation.password_validators_help_text_html()
        # Default paling aman: Penilai, bukan Admin (yang kebetulan urutan pertama)
        self.fields["peran"].initial = Group.objects.filter(name="Penilai").first()

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Kedua kata sandi tidak sama.")
        elif p1:
            calon = self.instance
            calon.username = data.get("username", "")
            calon.first_name = data.get("first_name", "")
            try:
                password_validation.validate_password(p1, calon)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return data

    def save(self, commit=True):
        user = forms.ModelForm.save(self, commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
            self.simpan_peran(user)
        return user


class SandiForm(GayaFormMixin, SetPasswordForm):
    """Admin mengatur ulang kata sandi pengguna lain."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = "Kata sandi baru"
        self.fields["new_password2"].label = "Ulangi kata sandi baru"
        self.terapkan_gaya()


class GantiSandiForm(GayaFormMixin, PasswordChangeForm):
    """Pengguna mengganti kata sandinya sendiri (wajib memasukkan sandi lama)."""

    error_messages = {
        **PasswordChangeForm.error_messages,
        "password_incorrect": "Kata sandi lama salah.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Kata sandi lama"
        self.fields["new_password1"].label = "Kata sandi baru"
        self.fields["new_password2"].label = "Ulangi kata sandi baru"
        self.terapkan_gaya()
