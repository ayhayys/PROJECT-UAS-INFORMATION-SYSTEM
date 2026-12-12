from .peran import ADMIN, PENILAI, PIMPINAN, peran_user


def peran(request):
    """Variabel {{ peran.admin }}, {{ peran.penilai }}, {{ peran.pimpinan }} untuk menu sesuai peran."""
    milik = peran_user(request.user)
    return {
        "peran": {
            "admin": ADMIN in milik,
            "penilai": PENILAI in milik,
            "pimpinan": PIMPINAN in milik,
        }
    }
