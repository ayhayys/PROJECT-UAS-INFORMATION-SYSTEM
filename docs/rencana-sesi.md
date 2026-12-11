# Rencana Sesi Pengerjaan

Pembangunan web dibagi menjadi **12 sesi**. Setiap sesi menghasilkan **2 commit** (bagian a dan b),
total **24 commit**, **6 commit per anggota**. Pembagian mengikuti kepemilikan modul (satu app = satu orang),
sehingga setiap anggota punya fitur yang tercatat atas namanya sendiri.

Target selesai: **Selasa, 15 Desember 2026**. Aplikasi ditargetkan rampung **Senin, 14 Desember**,
sehingga tanggal 15 menjadi cadangan untuk data asli RT, training ulang, laporan, dan latihan demo.

## Pembagian modul

| Anggota | NIM | Modul / app | Sesi |
|---|---|---|---|
| Yahya | 240605110211 | Fondasi, `accounts` (login, peran, dashboard, pengguna) | 01, 02, 03 |
| Zaky | 240605110006 | `kriteria`, landing page, `laporan` | 04, 10, 11 |
| Irfan | 240605110095 | `penilaian` (alternatif, import CSV, penilaian, WP, ranking) | 05, 06, 07 |
| Reski | 240605110245 | `prediksi` (training, evaluasi, mode pengguna), uji akhir | 08, 09, 12 |

## Jadwal dan nama commit

| Sesi | Jadwal | Oleh | Commit | Pesan commit |
|---|---|---|---|---|
| 01 | Jum 11 Des | Yahya | a | Tambah tema Tailwind, layout publik dan dashboard, serta komponen UI |
| | | Yahya | b | Tambah model kriteria, skala, label kelayakan dan perintah seed_awal |
| 02 | Jum 11 Des | Yahya | a | Tambah model alternatif, penilaian, hasil WP, dan model prediksi |
| | | Yahya | b | Tambah peran pengguna, pembatasan akses, dan halaman login |
| 03 | Jum 11 Des | Yahya | a | Tambah sidebar sesuai peran dan dashboard per peran |
| | | Yahya | b | Tambah kelola pengguna dan peran untuk admin |
| 04 | Sab 12 Des | Zaky | a | Tambah CRUD kriteria dengan bobot ternormalisasi |
| | | Zaky | b | Tambah kelola skala kriteria dan ambang label |
| 05 | Sab 12 Des | Irfan | a | Tambah CRUD data alternatif dengan pencarian dan filter |
| | | Irfan | b | Tambah import CSV alternatif dan perintah kosongkan_alternatif |
| 06 | Sab 12 Des | Irfan | a | Tambah form penilaian per keluarga |
| | | Irfan | b | Tambah fungsi perhitungan Weighted Product dan unit test |
| 07 | Min 13 Des | Irfan | a | Tambah hitung WP dan tabel ranking |
| | | Irfan | b | Tambah rincian perhitungan per keluarga dan pratinjau ambang |
| 08 | Min 13 Des | Reski | a | Tambah layanan training MLP dan Decision Tree |
| | | Reski | b | Tambah halaman evaluasi model dan confusion matrix |
| 09 | Min 13 Des | Reski | a | Tambah validasi prediksi terhadap label narasumber |
| | | Reski | b | Tambah mode pengguna untuk prediksi kelayakan |
| 10 | Sen 14 Des | Zaky | a | Tambah landing page dengan carousel kartu kriteria |
| | | Zaky | b | Tambah animasi kartu dan penyesuaian aksesibilitas |
| 11 | Sen 14 Des | Zaky | a | Tambah ekspor laporan ranking ke Excel |
| | | Zaky | b | Tambah ekspor laporan ranking ke PDF |
| 12 | Sen 14 Des | Reski | a | Tambah statistik dashboard dan penghalusan tampilan |
| | | Reski | b | Perbarui dokumentasi, uji menyeluruh, dan checklist UAT |
| — | Sel 15 Des | Semua | — | Cadangan: import data asli RT, latih ulang model, screenshot laporan, latihan demo |

## Status

| Sesi | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Status | ✅ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ | ⬜ |

⬜ belum, ⏳ berjalan, ✅ selesai (sudah di-merge ke `main`).

## Cara kerja tiap sesi

1. Pemegang sesi mengerjakan di **laptopnya sendiri**, dengan identitas Git miliknya
   (`git config user.name` dan `user.email` sesuai akun GitHub masing-masing).
2. `git switch main`, `git pull origin main`, lalu `python manage.py migrate`.
3. Buat branch `fitur/sesi-XX-<topik>`.
4. Kerjakan bagian a, cek (`python manage.py check` dan `python manage.py test`), lalu commit dengan pesan di tabel.
5. Kerjakan bagian b, cek lagi, lalu commit.
6. Push branch, buka Pull Request, minta satu anggota lain me-review, lalu merge.
7. Perbarui tabel Status di file ini.

Jangan commit atas nama anggota lain (misalnya dengan `git commit --author`). Riwayat commit harus
menunjukkan siapa yang benar-benar mengerjakan, dan setiap anggota harus bisa menjelaskan modulnya saat demo.
Jika memakai bantuan AI, tambahkan baris `Co-Authored-By` di pesan commit dan catat di lampiran laporan.
