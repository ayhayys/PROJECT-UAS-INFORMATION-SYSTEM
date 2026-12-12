from django.contrib.auth.forms import AuthenticationForm


class LoginForm(AuthenticationForm):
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
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-input"
        self.fields["username"].widget.attrs["autofocus"] = True
