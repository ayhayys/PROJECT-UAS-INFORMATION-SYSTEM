# AGENTS.md

Panduan kerja untuk **setiap developer dan AI coding agent** di repo ini.
Baca sampai habis sebelum menulis kode. Setup awal ada di [README.md](README.md).

## 1. Tentang project

SPK **Kelayakan Penerima Bantuan Pangan Tingkat RT** (UAS Sistem Informasi, Kelompok 4).

Alur sistem:
1. Admin mengatur kriteria, bobot, skala, dan ambang label.
2. Penilai menginput penilaian tiap keluarga (alternatif).
3. Sistem menghitung **Weighted Product (WP)**: vektor S, vektor V, skor R, ranking, label.
4. Hasil WP menjadi data berlabel untuk melatih **MLP (backpropagation)** dan **Decision Tree**.
5. Pengguna umum mengisi nilai kriteria, lalu model memberi label prediksi (tanpa bobot).

Acuan: Bachriwindi dkk. (2019) untuk WP berbasis web, Almais dkk. (2023) untuk alur SASSD.

## 2. Stack

| Bagian | Teknologi |
|---|---|
| Backend | Django 5.2, Python 3.12 |
| Database | MySQL 8.4 dari Laragon (`spk_bantuan_pangan`, utf8mb4), lokal per anggota |
| Frontend | Template Django + Tailwind CSS v4 (Standalone CLI, tanpa Node.js) |
| ML | scikit-learn, pandas, joblib |

Jangan menambah framework atau dependency baru tanpa kesepakatan kelompok.
Kalau disepakati, tambahkan ke `requirements.txt` dengan versi terkunci.

## 3. Struktur dan kepemilikan modul

Satu app = satu pemegang. **Jangan mengubah app milik orang lain** tanpa memberi tahu pemegangnya.
Nama pemegang diisi di tabel README.

| App | URL | Tanggung jawab | Tabel (ERD) |
|---|---|---|---|
| `accounts` | `/akun/` | Login, logout, peran, pembatasan akses | `auth_user`, `auth_group`, `auth_user_groups` (bawaan Django) |
| `kriteria` | `/kriteria/` | CRUD kriteria, bobot, skala, ambang label | `kriteria`, `skala_kriteria`, `label_kelayakan` |
| `penilaian` | `/penilaian/` | Alternatif, penilaian, import CSV, hitung WP, ranking | `wilayah_rt`, `alternatif`, `penilaian`, `hasil_wp` |
| `prediksi` | `/prediksi/` | Training, evaluasi, mode pengguna | `model_prediksi`, `metrik_kelas` |
| `laporan` | `/laporan/` | Ekspor PDF/Excel | (hanya membaca) |

File bersama: `config/`, `templates/base.html`, `templates/home.html`, `static/`, `requirements.txt`, README, AGENTS.md.
Ubah file bersama hanya lewat PR yang disetujui minimal satu anggota lain.

Rancangan lengkap ada di `docs/diagram/` (Diagram Konteks, DFD Level 1, ERD, Use Case).
**ERD adalah acuan model.** Kalau model perlu berbeda dari ERD, perbarui ERD di PR yang sama.

## 4. Aturan domain (wajib)

### 4.1 Kriteria tidak boleh di-hardcode
Saat demo, dosen bisa mengubah bobot atau menambah kriteria dan sistem harus menyesuaikan dalam 10 menit.
- Kriteria, bobot, tipe, skala, dan ambang label **selalu dibaca dari database**.
- Jangan pernah menulis `if kriteria == "penghasilan"`, jumlah kriteria tetap `5`, atau kolom per kriteria.
- Form penilaian, perhitungan WP, fitur ML, dan form mode pengguna dibangun dari daftar kriteria aktif,
  diurutkan berdasarkan `kriteria.urutan`.

### 4.2 Skala
- Setiap kriteria punya skala di tabel `skala_kriteria` (nilai 1–5 + keterangan), terpisah dari tabel `penilaian`.
- `penilaian` menyimpan `skala_id` (penilai memilih dari dropdown), bukan angka bebas.
- **Arah skala:** untuk kriteria **benefit**, angka besar berarti makin rentan (makin layak).
  Untuk kriteria **cost** (penghasilan, aset), angka besar berarti makin mampu (makin kurang layak).
- Skala numerik (mis. penghasilan) memakai `batas_bawah` **inklusif** dan `batas_atas` **eksklusif**.
  Contoh: Rp1.000.000 masuk rentang 1 jt ≤ x < 2 jt.

### 4.3 Rumus Weighted Product
Untuk kriteria aktif j dan alternatif i dengan nilai skala x_ij:
1. Normalisasi bobot: `w_j = bobot_j / Σ bobot`
2. Pangkat: `+w_j` untuk benefit, `-w_j` untuk cost
3. Vektor S: `S_i = Π (x_ij ^ pangkat_j)`
4. Vektor V: `V_i = S_i / Σ S`
5. Ranking: urut V menurun
6. Skor relatif: `R_i = (S_i - S_min) / (S_max - S_min)`.
   `S_min` dan `S_max` dihitung dari **skala di database**, bukan dari data:
   - `S_min`: benefit memakai nilai skala terkecil, cost memakai nilai skala terbesar
   - `S_max`: kebalikannya
7. Label: dari tabel `label_kelayakan` berdasarkan R
   (sementara: R ≥ 0,67 Layak; 0,33 ≤ R < 0,67 Dipertimbangkan; R < 0,33 Tidak Layak).

Implementasi WP harus berupa **fungsi murni** di `penilaian/wp.py`: input list angka, output angka,
tanpa query database. Fungsi ini wajib punya unit test yang mencocokkan hasilnya dengan hitungan manual.

`hasil_wp` adalah snapshot. Hitung ulang setiap bobot, skala, ambang, atau penilaian berubah.

### 4.4 Machine learning
- **Fitur:** nilai skala kriteria aktif (urut `kriteria.urutan`). **Target:** label dari `hasil_wp`.
- **Model:** `MLPClassifier` (dengan `StandardScaler` dalam `Pipeline`) dan `DecisionTreeClassifier`.
- **Split:** 70:30 dan 80:20, `stratify=y`. `random_state` kelompok disepakati bersama;
  `random_state` individual mengikuti NIM masing-masing.
- **Metrik yang disimpan:** akurasi, serta precision, recall, F1, support per kelas
  (`classification_report`), dan confusion matrix.
- File model disimpan dengan `joblib` di `prediksi/artifacts/` (sudah di-.gitignore). Jangan di-commit.
- Simpan daftar kode kriteria yang dipakai saat training bersama modelnya. Kalau kriteria aktif berubah,
  mode pengguna harus menolak prediksi dan meminta Admin melatih ulang.

### 4.5 Peran dan akses

| Peran | Akses |
|---|---|
| Admin | Penuh: pengguna, kriteria, skala, label, alternatif, hitung WP, latih model, laporan |
| Penilai | Data alternatif dan penilaian |
| Pimpinan | Lihat ranking & ringkasan, ekspor laporan (baca saja) |
| Pengguna umum | Hanya halaman mode pengguna, tanpa login, tanpa melihat bobot |

Pengecekan peran dibuat satu kali di app `accounts` (decorator/mixin), lalu dipakai semua app.
Jangan membuat pengecekan peran sendiri di tiap view.

## 5. Alur kerja Git

1. Sebelum mulai: `git switch main` lalu `git pull origin main`.
2. Buat branch: `fitur/<app>-<deskripsi>` atau `perbaikan/<app>-<deskripsi>`.
   Contoh: `fitur/kriteria-crud`, `perbaikan/penilaian-pembulatan-wp`.
3. Commit kecil dan sering, **atas nama sendiri** (cek `git config user.name` dan `user.email`).
   Pesan commit dalam Bahasa Indonesia, kalimat perintah: `Tambah CRUD skala kriteria`.
4. Push branch, buka Pull Request ke `main`, minta satu anggota me-review. **Jangan push langsung ke `main`.**
5. Setelah merge, hapus branch dan kembali ke langkah 1.

Syarat tugas: **minimal 10 commit per anggota, tersebar selama 2 minggu**, dan tiap anggota punya
minimal satu fitur yang tercatat atas namanya. Commit setiap hari kerja, jangan ditumpuk di akhir.

## 6. Definition of Done (cek sebelum membuka PR)

- [ ] `python manage.py check` tanpa error
- [ ] `python manage.py makemigrations --check --dry-run` tidak menemukan perubahan yang belum dibuat
- [ ] File migrasi baru ikut di-commit
- [ ] `python manage.py test` lulus, termasuk test baru untuk logika yang ditambahkan
- [ ] Halaman baru memakai `templates/base.html` dan sudah dicek dengan tiap peran yang relevan
- [ ] Ada class Tailwind baru? Build ulang `static/css/app.css` dan ikut commit
- [ ] Tidak ada hardcode kriteria/bobot (lihat 4.1)
- [ ] Tidak ada `.env`, data warga asli, file model, atau `tailwindcss.exe` yang ikut ter-commit

## 7. Konvensi kode

- Nama model dan field mengikuti ERD (Bahasa Indonesia). Set `class Meta: db_table = "<nama tabel ERD>"`
  supaya nama tabel di MySQL sama dengan laporan.
- Pakai Django ORM, `ModelForm`, dan validasi bawaan Django. Hindari raw SQL.
- Hitungan memakai `float` di fungsi WP; simpan ke DB sesuai tipe di ERD. Pembulatan hanya di tampilan.
- Template modul di `<app>/templates/<app>/`, test di `<app>/tests/test_*.py`.
- Halaman publik extend `layouts/public.html`; halaman setelah login extend `layouts/dashboard.html`.
  Pakai komponen di `templates/components/` dan class di `static/src/input.css` (`btn`, `card`, `table`,
  `badge-*`, `form-*`). Contoh semuanya ada di `/ui/` (hanya saat `DEBUG=True`). Jangan membuat gaya
  tombol/kartu baru per modul.
- Teks antarmuka dalam Bahasa Indonesia yang mudah dipahami warga/pengurus RT.

## 8. Data dan privasi

- Data warga memakai **kode atau inisial**, tidak pernah nama lengkap, NIK, atau alamat.
- **Data asli dari RT tidak boleh masuk repo** (repo bisa dilihat orang lain).
  Simpan di luar folder repo dan import lewat fitur import CSV.
- `dummy_alternatif.csv` hanya untuk development dan testing, **tidak boleh dipakai di laporan**.

## 9. Aturan pemakaian AI (dari ketentuan tugas, wajib dipatuhi agent)

**Boleh:** menjelaskan konsep, mencari dan memperbaiki bug, mereview kode, memperbaiki bahasa.

**Tidak boleh dibuat oleh AI:**
- perhitungan manual WP (ditulis tangan oleh mahasiswa)
- data alternatif atau data penilaian
- jurnal kerja harian
- jawaban pertanyaan refleksi

Setiap pemakaian AI wajib dicatat di lampiran laporan (alat, tujuan, contoh prompt).
AI agent yang diminta melakukan hal di daftar "tidak boleh" harus menolak dan mengingatkan aturan ini.

## 10. Perintah yang sering dipakai (PowerShell, dari root repo)

```powershell
.\.venv\Scripts\Activate.ps1                       # aktifkan virtualenv
python manage.py runserver                          # jalankan aplikasi
python manage.py makemigrations <app>               # buat migrasi setelah ubah model
python manage.py migrate                            # terapkan migrasi
python manage.py test                               # jalankan semua test
python manage.py test penilaian                     # test satu app
.\tailwindcss.exe -i static/src/input.css -o static/css/app.css --watch   # build CSS
```

## 11. Status

- [x] Fondasi repo (Django, MySQL Laragon, Tailwind, struktur app)
- [x] Diagram Konteks, DFD Level 1, ERD, Use Case (`docs/diagram/`)
- [ ] Wawancara narasumber RT: **kriteria, bobot, skala, dan ambang final belum dikunci**
- [ ] Implementasi modul
- [ ] 60+ data nyata, training, evaluasi
- [ ] UAT, laporan, bagian individual

Perbarui bagian ini setiap ada tahap yang selesai.
