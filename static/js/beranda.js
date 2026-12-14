// Carousel kartu kriteria di landing page + kartu yang "membuka" menjadi dialog detail.
{
  const track = document.querySelector("[data-carousel]");
  if (track) {
    const kartu = [...track.querySelectorAll("[data-kartu]")];
    const tombolPrev = document.querySelector("[data-prev]");
    const tombolNext = document.querySelector("[data-next]");
    const nomor = document.querySelector("[data-nomor]");
    const progres = document.querySelector("[data-progres]");
    const kurangiGerak = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const langkah = () => {
      if (kartu.length < 2) return track.clientWidth;
      return kartu[1].offsetLeft - kartu[0].offsetLeft;
    };
    const indeksAktif = () => Math.min(kartu.length - 1, Math.round(track.scrollLeft / langkah()));

    const perbarui = () => {
      const i = indeksAktif();
      nomor.textContent = String(i + 1).padStart(2, "0");
      progres.style.width = `${((i + 1) / kartu.length) * 100}%`;
      tombolPrev.disabled = track.scrollLeft <= 2;
      tombolNext.disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 2;
    };

    const geser = (arah) => track.scrollBy({ left: arah * langkah(), behavior: kurangiGerak ? "auto" : "smooth" });
    tombolPrev.addEventListener("click", () => geser(-1));
    tombolNext.addEventListener("click", () => geser(1));
    track.addEventListener("scroll", perbarui, { passive: true });
    track.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") { e.preventDefault(); geser(1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); geser(-1); }
    });
    window.addEventListener("resize", perbarui);
    perbarui();
  }

  // Kartu membuka: dialog tumbuh dari posisi kartu yang diklik
  for (const tombol of document.querySelectorAll("[data-buka]")) {
    tombol.addEventListener("click", () => {
      const dialog = document.getElementById(tombol.dataset.buka);
      if (!dialog) return;
      const kotak = tombol.getBoundingClientRect();
      dialog.style.setProperty("--asal-x", `${kotak.left + kotak.width / 2 - window.innerWidth / 2}px`);
      dialog.style.setProperty("--asal-y", `${kotak.top + kotak.height / 2 - window.innerHeight / 2}px`);
      dialog.showModal();
      dialog.querySelector("[data-tutup]")?.focus();
    });
  }
  for (const dialog of document.querySelectorAll(".kartu-dialog")) {
    dialog.querySelector("[data-tutup]")?.addEventListener("click", () => dialog.close());
    // klik di luar isi dialog (backdrop) menutup dialog
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
  }
}
