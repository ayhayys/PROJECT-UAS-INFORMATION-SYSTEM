// Animasi halaman dengan GSAP. Template cukup memberi atribut, tanpa kode animasi per halaman.
//
//   data-animasi="naik"          elemen muncul dari bawah saat halaman dibuka
//   data-animasi="hasil"         kotak hasil muncul membesar halus
//   data-animasi-grup="naik"     anak-anak elemen muncul bergantian (dari bawah)
//   data-animasi-grup="kanan"    anak-anak elemen muncul bergantian (dari kanan)
//   data-gulir                   tambahan: animasi baru jalan saat elemen tergulir ke layar
//                                (berlaku juga untuk data-hitung dan data-batang)
//   data-tunda="0.3"             tambahan: jeda sebelum mulai (detik)
//   data-huruf                   teks muncul huruf demi huruf
//   data-hitung                  angka menghitung naik dari 0 (mis. 60 atau 0,83)
//   data-batang                  batang progres memanjang dari 0 ke lebarnya
//   data-animasi-baris           <tbody>: 10 baris pertama muncul bergantian
//   data-parallaks               kartu: gambar di dalamnya bergeser sedikit mengikuti kursor
//   data-melayang                cahaya latar bergeser pelan bolak-balik tanpa henti
//
// Isi halaman tetap tampil normal jika JavaScript mati atau pengguna memilih "kurangi animasi".
(function () {
  var akar = document.documentElement;
  function selesai() { akar.classList.remove("animasi"); }

  if (!window.gsap || !akar.classList.contains("animasi")) { selesai(); return; }
  var gsap = window.gsap;
  if (window.ScrollTrigger) gsap.registerPlugin(window.ScrollTrigger);

  var EASE = "power3.out";
  function tunda(el) { return parseFloat(el.getAttribute("data-tunda")) || 0; }
  function gulir(el) {
    return el.hasAttribute("data-gulir") && window.ScrollTrigger ? { trigger: el, start: "top 85%", once: true } : undefined;
  }
  function semua(selektor) { return Array.prototype.slice.call(document.querySelectorAll(selektor)); }

  // Elemen tunggal
  semua('[data-animasi="naik"]').forEach(function (el) {
    gsap.fromTo(el, { autoAlpha: 0, y: 28 },
      { autoAlpha: 1, y: 0, duration: 0.8, ease: EASE, delay: tunda(el), scrollTrigger: gulir(el) });
  });
  semua('[data-animasi="hasil"]').forEach(function (el) {
    gsap.fromTo(el, { autoAlpha: 0, scale: 0.94, y: 16 },
      { autoAlpha: 1, scale: 1, y: 0, duration: 0.7, ease: "back.out(1.6)", delay: tunda(el) });
  });

  // Grup: anak muncul bergantian
  semua("[data-animasi-grup]").forEach(function (grup) {
    var dariKanan = grup.getAttribute("data-animasi-grup") === "kanan";
    gsap.fromTo(grup.children, { autoAlpha: 0, x: dariKanan ? 60 : 0, y: dariKanan ? 0 : 28 },
      { autoAlpha: 1, x: 0, y: 0, duration: 0.7, ease: EASE, stagger: 0.12, delay: tunda(grup), scrollTrigger: gulir(grup) });
  });

  // Huruf demi huruf; pembaca layar tetap membaca teks utuh lewat aria-label
  semua("[data-huruf]").forEach(function (el) {
    var teks = el.textContent.trim();
    el.setAttribute("aria-label", teks);
    el.textContent = "";
    var huruf = [];
    // Tiap kata dibungkus utuh supaya baris hanya patah di antara kata, bukan di tengah kata
    teks.split(/\s+/).forEach(function (kata, i) {
      if (i) el.appendChild(document.createTextNode(" "));
      var bungkus = document.createElement("span");
      bungkus.setAttribute("aria-hidden", "true");
      bungkus.style.display = "inline-block";
      bungkus.style.whiteSpace = "nowrap";
      kata.split("").forEach(function (h) {
        var span = document.createElement("span");
        span.style.display = "inline-block";
        span.textContent = h;
        bungkus.appendChild(span);
        huruf.push(span);
      });
      el.appendChild(bungkus);
    });
    gsap.fromTo(huruf, { autoAlpha: 0, y: "0.4em" },
      { autoAlpha: 1, y: 0, duration: 0.45, ease: EASE, stagger: 0.04, delay: tunda(el) + 0.25 });
  });

  // Angka menghitung naik. Hanya angka murni (60, 0,83, 1.250); teks lain dibiarkan.
  semua("[data-hitung]").forEach(function (el) {
    var asli = el.textContent.trim();
    var cocok = asli.match(/^(\d+)([.,](\d+))?$/);
    if (!cocok) return;
    var pemisah = cocok[2] ? cocok[2].charAt(0) : "";
    var desimal = cocok[3] ? cocok[3].length : 0;
    var target = parseFloat(cocok[1] + (desimal ? "." + cocok[3] : ""));
    var nilai = { n: 0 };
    // Yang menunggu digulir langsung ditampilkan 0, supaya tidak meloncat dari angka akhir ke 0
    if (gulir(el)) el.textContent = pemisah ? (0).toFixed(desimal).replace(".", pemisah) : (0).toFixed(desimal);
    gsap.to(nilai, {
      n: target, duration: 1.2, ease: "power2.out", delay: tunda(el), scrollTrigger: gulir(el),
      onUpdate: function () {
        var teks = nilai.n.toFixed(desimal);
        el.textContent = pemisah ? teks.replace(".", pemisah) : teks;
      },
      onComplete: function () { el.textContent = asli; },
    });
  });

  // Batang progres. Lebar akhir berasal dari style="width: ..%" di template, jadi jangan dihapus.
  semua("[data-batang]").forEach(function (el) {
    gsap.fromTo(el, { width: 0 },
      { width: el.style.width, duration: 1.1, ease: EASE, delay: 0.2 + tunda(el), scrollTrigger: gulir(el) });
  });

  // Baris tabel (dibatasi 10 supaya tabel panjang tidak terasa lambat)
  semua("[data-animasi-baris]").forEach(function (tbody) {
    var baris = Array.prototype.slice.call(tbody.children, 0, 10);
    gsap.fromTo(baris, { autoAlpha: 0, y: 10 },
      { autoAlpha: 1, y: 0, duration: 0.45, ease: EASE, stagger: 0.05, delay: 0.15, clearProps: "transform" });
  });

  // Cahaya latar melayang pelan; tiap elemen punya arah dan durasi sendiri
  semua("[data-melayang]").forEach(function (el, i) {
    gsap.to(el, {
      x: i % 2 ? 90 : -110, y: i % 2 ? -60 : 70, scale: 1.15,
      duration: 9 + i * 3, ease: "sine.inOut", repeat: -1, yoyo: true,
    });
  });

  // Parallaks gambar kartu (hanya perangkat dengan mouse)
  if (window.matchMedia("(hover: hover)").matches) {
    semua("[data-parallaks]").forEach(function (kartu) {
      var img = kartu.querySelector("img");
      if (!img) return;
      kartu.addEventListener("mousemove", function (e) {
        var kotak = kartu.getBoundingClientRect();
        var x = (e.clientX - kotak.left) / kotak.width - 0.5;
        var y = (e.clientY - kotak.top) / kotak.height - 0.5;
        gsap.to(img, { x: x * -16, y: y * -16, scale: 1.08, duration: 0.6, ease: "power2.out" });
      });
      kartu.addEventListener("mouseleave", function () {
        gsap.to(img, { x: 0, y: 0, scale: 1, duration: 0.8, ease: EASE });
      });
    });
  }

  selesai();
})();
