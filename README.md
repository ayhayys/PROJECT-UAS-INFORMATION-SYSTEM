# SPK Kelayakan Penerima Bantuan Pangan RT (Kelompok 4)

Aplikasi web SPK metode Weighted Product (WP) dengan prediksi label kelayakan
(backpropagation dan pohon keputusan). Stack: Django, MySQL (Laragon), Tailwind CSS,
scikit-learn, pandas. Detail kebutuhan ada di PRD.

## Struktur modul

Satu app Django = satu pemegang modul, supaya pekerjaan tidak saling bertabrakan.
Tiap app sudah punya `urls.py` sendiri dan sudah terpasang di `config/urls.py`,
jadi kalian tidak perlu mengubah `config/urls.py` maupun `INSTALLED_APPS`.

| App | URL | Isi | Pemegang |
|---|---|---|---|
| `accounts` | `/akun/` | Login, logout, peran (admin, penilai, pimpinan) | Yahya |
| `kriteria` | `/kriteria/` | CRUD kriteria, tipe benefit/cost, bobot, skala | Reski |
| `penilaian` | `/penilaian/` | Data alternatif, penilaian, hitung WP (S, V, R), ranking, label | Irfan |
| `prediksi` | `/prediksi/` | Training & evaluasi model, mode pengguna | Zaky |
| `laporan` | `/laporan/` | Ekspor laporan PDF/Excel | Reski |

Jadwal sesi, panduan kerja tim, dan diagram dibagikan di luar repo (grup kelompok).
Simpan di folder `docs/` dan file `AGENTS.md` di root repo lokal; keduanya sudah di-`.gitignore`.

Template bersama ada di `templates/` (`base.html`, `home.html`). Template milik modul
taruh di `<app>/templates/<app>/...`. Test taruh di `<app>/tests/`.

## Setup pertama kali (Windows)

Syarat: Python 3.12, Git, dan Laragon (MySQL).

1. **Nyalakan MySQL Laragon**: buka Laragon, klik **Start All**.
2. **Buat database** (sekali saja). Di Laragon klik **Database** (HeidiSQL), lalu jalankan:
   ```sql
   CREATE DATABASE spk_bantuan_pangan CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
3. **Clone dan siapkan environment** (PowerShell, di folder repo):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```
   Lalu buka `.env` dan isi `SECRET_KEY` dengan teks acak. Kalau MySQL Laragon kalian
   memakai password atau port lain, sesuaikan `DB_PASSWORD` / `DB_PORT`.
4. **Migrasi dan buat akun admin**:
   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```
5. **Jalankan**:
   ```powershell
   python manage.py runserver
   ```
   Buka http://127.0.0.1:8000

Jika `Activate.ps1` ditolak PowerShell, jalankan sekali:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Tailwind CSS

Dipakai **Tailwind standalone CLI** (tanpa Node.js) supaya aplikasi tetap tampil saat
demo tanpa internet. File `tailwindcss.exe` tidak di-commit (ukurannya ~110 MB).

1. Unduh `tailwindcss-windows-x64.exe` dari halaman rilis resmi
   https://github.com/tailwindlabs/tailwindcss/releases/latest
2. Ganti namanya menjadi `tailwindcss.exe` dan taruh di root repo.
3. Build CSS:
   ```powershell
   .\tailwindcss.exe -i static/src/input.css -o static/css/app.css --watch
   ```
   `--watch` membuat CSS diperbarui otomatis tiap kali template disimpan. Tanpa
   `--watch` untuk build sekali.

`static/css/app.css` **di-commit** supaya aplikasi tetap rapi walau belum build.
Kalau terjadi konflik Git di file itu, ambil versi mana saja, build ulang, lalu commit.

## Alur kerja Git

- Jangan push langsung ke `main`. Buat branch per fitur: `git switch -c fitur/kriteria-crud`.
- `git pull origin main` sebelum mulai kerja.
- Commit kecil dan sering, atas nama sendiri (cek `git config user.name`). Syarat tugas:
  minimal 10 commit tersebar selama 2 minggu per anggota.
- Gabungkan lewat Pull Request, minta satu teman me-review.
- Ubah model? Jalankan `python manage.py makemigrations <app>` dan commit file migrasinya.
  Teman lain cukup `python manage.py migrate` setelah pull.
- Jangan commit `.env`, `.venv/`, `tailwindcss.exe`, atau file model hasil training.

## Diagram

Diagram Konteks, DFD Level 1, ERD, dan Use Case Diagram (format `.drawio`) dibagikan di luar repo.
Buka dan edit gratis di https://app.diagrams.net (atau draw.io desktop), lalu
**File → Export as → PNG** untuk dimasukkan ke laporan.

## Catatan penting

- Kriteria, bobot, dan skala **wajib disimpan di database**, bukan di-hardcode
  (dosen bisa mengubah bobot atau menambah kriteria saat demo).
- `dummy_alternatif.csv` hanya untuk uji coba saat development. Data laporan harus
  data nyata dari narasumber RT.
- Semua pemakaian AI dideklarasikan di lampiran laporan (alat, tujuan, contoh prompt).
  Fondasi repo ini disiapkan dengan bantuan Claude Code.
