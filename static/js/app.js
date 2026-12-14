// Perilaku kecil yang dipakai semua halaman.
(function () {
  // 1. Konfirmasi sebelum aksi yang tidak bisa dibatalkan: <form data-konfirmasi="Teks pertanyaan">
  document.addEventListener("submit", function (event) {
    var pesan = event.target.getAttribute && event.target.getAttribute("data-konfirmasi");
    if (pesan && !window.confirm(pesan)) event.preventDefault();
  });

  // 2. Pesan validasi bawaan browser dalam Bahasa Indonesia
  function pesanUntuk(el) {
    if (el.validity.valueMissing) {
      if (el.type === "radio" || el.type === "checkbox") return "Pilih salah satu pilihan.";
      if (el.tagName === "SELECT") return "Pilih salah satu dari daftar.";
      if (el.type === "file") return "Pilih file terlebih dahulu.";
      return "Isian ini wajib diisi.";
    }
    if (el.validity.typeMismatch) return "Format isian tidak sesuai.";
    if (el.validity.badInput || el.validity.stepMismatch) return "Masukkan angka yang benar.";
    if (el.validity.rangeUnderflow) return "Nilai minimal " + el.min + ".";
    if (el.validity.rangeOverflow) return "Nilai maksimal " + el.max + ".";
    if (el.validity.tooLong) return "Isian terlalu panjang.";
    return "";
  }
  document.addEventListener("invalid", function (event) {
    var el = event.target;
    el.setCustomValidity("");
    if (!el.validity.valid) el.setCustomValidity(pesanUntuk(el));
  }, true);
  function bersihkan(event) {
    var el = event.target;
    if (!el.setCustomValidity) return;
    if (el.type === "radio" && el.form) {
      el.form.querySelectorAll('input[name="' + el.name + '"]').forEach(function (r) { r.setCustomValidity(""); });
    } else {
      el.setCustomValidity("");
    }
  }
  document.addEventListener("input", bersihkan, true);
  document.addEventListener("change", bersihkan, true);
})();
