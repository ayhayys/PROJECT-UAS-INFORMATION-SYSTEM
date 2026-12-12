"""
Latih model prediksi dari terminal. Berguna untuk bagian individual (random_state dan split dari NIM).

    python manage.py latih_model --random-state 211                    # 4 kombinasi
    python manage.py latih_model --random-state 211 --rasio-uji 0.20   # MLP dan DT, 80:20 saja
    python manage.py latih_model --random-state 211 --algoritma dt --rasio-uji 0.30
"""
from django.core.management.base import BaseCommand, CommandError

from prediksi import pelatihan
from prediksi.models import ModelPrediksi


class Command(BaseCommand):
    help = "Latih model MLP dan/atau Decision Tree dari hasil WP terbaru."

    def add_arguments(self, parser):
        parser.add_argument("--random-state", type=int, required=True)
        parser.add_argument("--algoritma", choices=[ModelPrediksi.ALGORITMA_MLP, ModelPrediksi.ALGORITMA_DT])
        parser.add_argument("--rasio-uji", choices=["0.30", "0.20"], help="0.30 = 70:30, 0.20 = 80:20")

    def handle(self, *args, random_state, algoritma=None, rasio_uji=None, **options):
        try:
            dataset = pelatihan.siapkan_dataset()
        except pelatihan.PelatihanGagal as error:
            raise CommandError(str(error)) from None
        daftar_algoritma = [algoritma] if algoritma else list(pelatihan.ALGORITMA)
        daftar_rasio = [rasio_uji] if rasio_uji else [str(r) for r in pelatihan.RASIO_UJI]

        self.stdout.write(f"Dataset: {len(dataset['y'])} keluarga, kriteria {', '.join(dataset['kode_kriteria'])}")
        for alg in daftar_algoritma:
            for rasio in daftar_rasio:
                model = pelatihan.latih(alg, rasio, random_state, dataset)
                baris = [f"{model}  akurasi {model.akurasi}"]
                for m in model.metrik.select_related("label"):
                    baris.append(f"    {m.label.nama:<16} P={m.precision} R={m.recall} F1={m.f1} n={m.support}")
                self.stdout.write("\n".join(baris))
        self.stdout.write(self.style.SUCCESS("Selesai. Lihat perbandingannya di halaman Model Prediksi."))
