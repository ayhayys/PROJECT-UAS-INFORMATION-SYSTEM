# Checklist UAT (User Acceptance Testing)

Daftar skenario uji penerimaan untuk SPK Kelayakan Penerima Bantuan Pangan RT.
Jalankan bersama pengguna (pengurus RT atau perwakilannya) dengan **data nyata hasil wawancara**,
bukan `dummy_alternatif.csv`.

Cara mengisi:
- **Hasil**: `Lulus` / `Gagal`, diisi saat pengujian berlangsung.
- **Catatan**: apa yang terjadi kalau berbeda dari hasil yang diharapkan, atau masukan pengguna.
- Kolom penguji, tanggal, dan hasil **diisi oleh kelompok**, bukan oleh AI.

| Penguji | Peran saat menguji | Tanggal | Perangkat / browser |
|---|---|---|---|
| | | | |

## A. Akses dan peran

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil | Catatan |
|---|---|---|---|---|---|
| A1 | Login berhasil | Masuk dengan akun Admin | Diarahkan ke Dashboard, nama dan peran tampil | | |
| A2 | Login gagal | Masuk dengan sandi salah | Pesan "Nama pengguna atau kata sandi salah", tetap di halaman login | | |
| A3 | Menu sesuai peran | Login bergantian sebagai Admin, Penilai, Pimpinan | Admin: semua menu. Penilai: Dashboard, Data Keluarga. Pimpinan: Dashboard, Hasil & Peringkat, Laporan | | |
| A4 | Akses ditolak | Sebagai Penilai, buka `/kriteria/` dan `/laporan/` lewat alamat langsung | Halaman "Akses ditolak" (403) | | |
| A5 | Tamu diarahkan | Tanpa login, buka `/dashboard/` | Diarahkan ke halaman login | | |
| A6 | Kelola pengguna | Admin menambah akun Penilai baru, lalu akun itu login | Akun baru bisa masuk dengan peran Penilai | | |
| A7 | Logout | Tekan Keluar | Kembali ke halaman login, halaman dashboard tidak bisa dibuka lagi tanpa login | | |

## B. Kriteria, skala, dan label (Admin)

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil | Catatan |
|---|---|---|---|---|---|
| B1 | Lihat kriteria | Buka Kriteria & Bobot | Kriteria hasil wawancara tampil dengan tipe dan bobot | | |
| B2 | Ubah bobot | Ubah bobot satu kriteria, simpan | Bobot tersimpan, bobot ternormalisasi ikut berubah | | |
| B3 | Tambah kriteria baru | Tambah kriteria + 5 skala | Kriteria muncul di form penilaian dan form mode pengguna tanpa mengubah kode | | |
| B4 | Hapus kriteria terpakai | Hapus kriteria yang sudah punya penilaian | Ditolak dengan pesan yang jelas | | |
| B5 | Ubah ambang label | Ubah batas label sehingga ada celah/tumpang tindih | Ditolak; rentang harus menutup 0 sampai 1 | | |

## C. Data keluarga dan penilaian (Penilai)

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil | Catatan |
|---|---|---|---|---|---|
| C1 | Tambah keluarga | Tambah keluarga dengan kode, nama (opsional, dengan izin warga), dan RT | Keluarga tersimpan; tidak ada kolom NIK atau alamat | | |
| C2 | Import CSV | Import file CSV data wawancara, petakan kolom, pratinjau, simpan | Jumlah keluarga yang masuk sesuai isi file; baris bermasalah dilaporkan | | |
| C3 | Isi penilaian | Pilih nilai skala tiap kriteria dari dropdown, Simpan & lanjut | Tersimpan dan langsung pindah ke keluarga berikutnya | | |
| C4 | Progres penilaian | Buka Dashboard | Persentase dan daftar keluarga yang belum lengkap sesuai; kode bisa diklik ke form nilai | | |
| C5 | Tampilan HP | Buka dashboard dari HP, tekan tombol Menu | Menu terbuka dan semua halaman bisa dicapai | | |
| C6 | Keputusan narasumber | Buka Data Keluarga → Keputusan narasumber, isi beberapa keluarga, simpan | Semua pilihan tersimpan sekaligus | | |
| C7 | Ganti kata sandi | Tekan Ganti kata sandi di menu, isi sandi lama dan baru | Sandi berganti dan tetap login | | |

## D. Perhitungan WP dan peringkat (Admin, Pimpinan)

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil | Catatan |
|---|---|---|---|---|---|
| D1 | Hitung WP | Admin menekan Hitung ulang WP | Peringkat dan label tampil untuk semua keluarga yang dinilai lengkap | | |
| D2 | Cocok dengan hitungan manual | Bandingkan S, V, R satu keluarga dengan hitungan tangan kelompok | Selisih hanya karena pembulatan | | |
| D3 | Rincian perhitungan | Klik kode keluarga di tabel hasil | Langkah pangkat, S, V, R tampil per kriteria | | |
| D4 | Peringatan hasil lama | Ubah satu penilaian tanpa menghitung ulang, buka Dashboard dan Laporan | Muncul peringatan bahwa hasil WP belum diperbarui | | |
| D5 | Pratinjau ambang | Geser batas label di Pratinjau ambang | Jumlah keluarga per label berubah tanpa menyimpan | | |
| D6 | Kesesuaian dengan narasumber | Bandingkan label sistem dengan keputusan RT | Dicatat jumlah yang sama/berbeda beserta alasannya | | |

## E. Model prediksi (Admin) dan mode pengguna (umum)

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil | Catatan |
|---|---|---|---|---|---|
| E1 | Latih model | Latih MLP dan Decision Tree pada split 70:30 dan 80:20 | Akurasi, metrik per kelas, dan confusion matrix tampil | | |
| E2 | Aktifkan model | Jadikan satu model aktif | Hanya satu model berstatus aktif | | |
| E3 | Mode pengguna | Tanpa login, isi form cek kelayakan | Label prediksi tampil; bobot tidak ditampilkan | | |
| E4 | Kriteria berubah | Ubah daftar kriteria aktif, lalu buka mode pengguna | Prediksi ditolak dan diminta melatih ulang model | | |

## F. Laporan (Admin, Pimpinan)

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil | Catatan |
|---|---|---|---|---|---|
| F1 | Halaman laporan | Pimpinan membuka Laporan | Ringkasan label, bobot, dan pratinjau peringkat tampil | | |
| F2 | Unduh Excel | Tekan Unduh Excel, buka di Excel | Sheet Peringkat, Bobot Kriteria, Ringkasan; isi sama dengan halaman | | |
| F3 | Unduh PDF | Tekan Unduh PDF, buka/cetak | Tabel rapi, nomor halaman, kolom tanda tangan Ketua RT | | |
| F4 | Data kosong | Buka Laporan sebelum WP dihitung | Pesan "Belum ada hasil untuk dilaporkan", tombol unduh tidak muncul | | |

## Kesimpulan UAT

| Total skenario | Lulus | Gagal | Perbaikan yang dilakukan |
|---|---|---|---|
| | | | |

Tanda tangan:

| Perwakilan kelompok | Pengguna / narasumber |
|---|---|
| | |
