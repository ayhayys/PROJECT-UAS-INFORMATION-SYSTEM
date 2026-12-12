"""
Training dan evaluasi model prediksi label kelayakan (meniru alur SASSD: hasil SPK WP menjadi data berlabel).

Fitur  : nilai skala tiap kriteria aktif, urut kriteria.urutan
Target : label dari hasil_wp
Model  : MLP (backpropagation, dengan StandardScaler) dan Decision Tree
Split  : 70:30 dan 80:20, stratify=y

File model disimpan dengan joblib di prediksi/artifacts/ (tidak ikut Git), bersama daftar kriteria,
urutan label, confusion matrix, dan daftar data uji yang salah prediksi.
"""
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import joblib
from django.conf import settings
from django.db import transaction
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from kriteria.models import LabelKelayakan
from penilaian import layanan as layanan_wp
from penilaian import wp
from penilaian.models import HasilWP

from .models import MetrikKelas, ModelPrediksi

FOLDER_MODEL = Path(settings.BASE_DIR) / "prediksi" / "artifacts"
RASIO_UJI = (Decimal("0.30"), Decimal("0.20"))
ALGORITMA = (ModelPrediksi.ALGORITMA_MLP, ModelPrediksi.ALGORITMA_DT)


class PelatihanGagal(Exception):
    pass


def siapkan_dataset():
    """
    Kembalikan dict: kode_kriteria, kode_alternatif, X, y (id label), label (urut).
    Hasil WP tersimpan harus sama dengan perhitungan dari data terbaru.
    """
    try:
        data, hasil = layanan_wp.hitung()
        ambang = layanan_wp.ambang_label()
    except layanan_wp.PerhitunganGagal as error:
        raise PelatihanGagal(str(error)) from None

    tersimpan = {h.alternatif_id: h.label_id for h in HasilWP.objects.all()}
    X, y = [], []
    for i, alternatif in enumerate(data.alternatif):
        label_sekarang = wp.label_untuk(hasil.r[i], ambang)
        if tersimpan.get(alternatif.pk) != getattr(label_sekarang, "pk", None):
            raise PelatihanGagal("Hasil WP belum diperbarui sesuai data terbaru. Tekan Hitung ulang WP terlebih dahulu.")
        X.append([float(n) for n in data.nilai[i]])
        y.append(label_sekarang.pk)

    labels = list(LabelKelayakan.objects.order_by("urutan"))
    jumlah_per_label = {lbl.pk: y.count(lbl.pk) for lbl in labels}
    kurang = [lbl.nama for lbl in labels if 0 < jumlah_per_label[lbl.pk] < 2]
    if len(y) < 10:
        raise PelatihanGagal(f"Data berlabel baru {len(y)} keluarga. Minimal 10 untuk training (target tugas 60+).")
    if kurang:
        raise PelatihanGagal(f"Label {', '.join(kurang)} hanya punya 1 data; stratified split butuh minimal 2 per label.")

    return {
        "kode_kriteria": [k.kode for k in data.kriteria],
        "kode_alternatif": [a.kode for a in data.alternatif],
        "X": X,
        "y": y,
        "label": [lbl for lbl in labels if jumlah_per_label[lbl.pk]],
    }


def buat_estimator(algoritma, random_state):
    if algoritma == ModelPrediksi.ALGORITMA_MLP:
        return make_pipeline(
            StandardScaler(),
            MLPClassifier(hidden_layer_sizes=(10,), max_iter=2000, random_state=random_state),
        )
    if algoritma == ModelPrediksi.ALGORITMA_DT:
        return DecisionTreeClassifier(random_state=random_state)
    raise ValueError(f"Algoritma tidak dikenal: {algoritma}")


def _path_file(algoritma, rasio_uji, random_state):
    stempel = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return FOLDER_MODEL / f"{algoritma}_uji{int(rasio_uji * 100)}_rs{random_state}_{stempel}.joblib"


@transaction.atomic
def latih(algoritma, rasio_uji, random_state, dataset=None):
    """Latih satu model, simpan file joblib, catat ModelPrediksi dan MetrikKelas. Kembalikan ModelPrediksi."""
    dataset = dataset or siapkan_dataset()
    rasio_uji = Decimal(str(rasio_uji))
    indeks = list(range(len(dataset["y"])))
    try:
        i_latih, i_uji = train_test_split(
            indeks, test_size=float(rasio_uji), random_state=random_state, stratify=dataset["y"],
        )
    except ValueError as error:
        raise PelatihanGagal(f"Pembagian data gagal: {error}") from None

    X_latih = [dataset["X"][i] for i in i_latih]
    y_latih = [dataset["y"][i] for i in i_latih]
    X_uji = [dataset["X"][i] for i in i_uji]
    y_uji = [dataset["y"][i] for i in i_uji]

    estimator = buat_estimator(algoritma, random_state)
    estimator.fit(X_latih, y_latih)
    y_prediksi = list(estimator.predict(X_uji))

    id_label = [lbl.pk for lbl in dataset["label"]]
    laporan = classification_report(y_uji, y_prediksi, labels=id_label, output_dict=True, zero_division=0)
    matriks = confusion_matrix(y_uji, y_prediksi, labels=id_label).tolist()
    salah = [
        {"kode": dataset["kode_alternatif"][i], "aktual": int(a), "prediksi": int(p)}
        for i, a, p in zip(i_uji, y_uji, y_prediksi) if a != p
    ]

    path = _path_file(algoritma, rasio_uji, random_state)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "estimator": estimator,
        "kode_kriteria": dataset["kode_kriteria"],
        "id_label": id_label,
        "confusion_matrix": matriks,
        "salah_prediksi": salah,
        "jumlah_latih": len(i_latih),
        "jumlah_uji": len(i_uji),
    }, path)

    model = ModelPrediksi.objects.create(
        algoritma=algoritma,
        rasio_uji=rasio_uji,
        random_state=random_state,
        akurasi=Decimal(str(round(accuracy_score(y_uji, y_prediksi), 4))),
        path_file=str(path.relative_to(settings.BASE_DIR)).replace("\\", "/"),
    )
    MetrikKelas.objects.bulk_create([
        MetrikKelas(
            model=model, label=lbl,
            precision=Decimal(str(round(laporan[str(lbl.pk)]["precision"], 4))),
            recall=Decimal(str(round(laporan[str(lbl.pk)]["recall"], 4))),
            f1=Decimal(str(round(laporan[str(lbl.pk)]["f1-score"], 4))),
            support=int(laporan[str(lbl.pk)]["support"]),
        )
        for lbl in dataset["label"]
    ])
    if not ModelPrediksi.objects.filter(aktif=True).exists():
        model.jadikan_aktif()
    return model


def latih_semua(random_state):
    """Latih 4 kombinasi (MLP & Decision Tree x 70:30 & 80:20) dengan dataset yang sama."""
    dataset = siapkan_dataset()
    return [latih(algoritma, rasio, random_state, dataset) for algoritma in ALGORITMA for rasio in RASIO_UJI]


def muat_berkas(model):
    """Isi file joblib sebuah model, atau None jika file sudah tidak ada."""
    path = Path(settings.BASE_DIR) / model.path_file
    return joblib.load(path) if path.exists() else None


def hapus_model(model):
    path = Path(settings.BASE_DIR) / model.path_file
    path.unlink(missing_ok=True)
    model.delete()
