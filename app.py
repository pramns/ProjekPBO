"""
app.py
------
Anggota 5: Bagus Tri Wijaya (20250140200)

Server web lokal berbasis Python standar (http.server) tanpa framework
dan tanpa paket tambahan. Menyajikan:
  * templates/index.html  -> kerangka halaman
  * static/style.css      -> tampilan
  * static/script.js      -> validasi, pratinjau urgensi, pencarian langsung

Jalankan:  python app.py
Buka:      http://localhost:8080

Data disimpan sementara di memori (list/dict Python) dan setiap perubahan
sesi dicatat otomatis ke data_konsultasi_maba.txt (lihat models_session.py).
"""

import html
import itertools
import os
import secrets
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, parse_qsl, urlparse

from models_base import Pengguna
from models_records import KATEGORI_VALID, CatatanKesulitan, DosenWali
from models_session import SesiKonsultasi
from models_users import MahasiswaBaru

# ----------------------------------------------------------------------------
# Konfigurasi
# ----------------------------------------------------------------------------
HOST = "0.0.0.0"
PORT = 8080

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_INDEX = os.path.join(BASE_DIR, "templates", "index.html")
STATIC_DIR = os.path.join(BASE_DIR, "static")
FILE_DATA = os.path.join(BASE_DIR, "data_konsultasi_maba.txt")

KUNCI = threading.Lock()          # melindungi daftar sesi/tips saat multi-thread
_numor_sesi = itertools.count(1)   # penghitung kode SES-001, SES-002, ...

# ----------------------------------------------------------------------------
# Penyimpanan sementara di memori
# ----------------------------------------------------------------------------
PENGGUNA: dict[str, Pengguna] = {}        # id_pengguna -> objek Pengguna
SESI: list[SesiKonsultasi] = []           # semua sesi konsultasi
TIPS: list[dict] = []                     # tips belajar dari dosen wali
SESI_TOKEN: dict[str, str] = {}           # token cookie -> id_pengguna


def esc(teks) -> str:
    """Escape teks pengguna agar aman disisipkan ke HTML."""
    return html.escape(str(teks))


def ambil(form: dict, kunci: str, default: str = "") -> str:
    nilai = form.get(kunci)
    return nilai[0].strip() if nilai else default


def kode_sesi_baru() -> str:
    return f"SES-{next(_numor_sesi):03d}"


# ----------------------------------------------------------------------------
# Data awal (akun demo + contoh keluhan + tips)
# ----------------------------------------------------------------------------
def buat_data_awal() -> None:
    if PENGGUNA:
        return

    dosen = DosenWali(
        id_pengguna="DOS001",
        nama="Tri Andi, S.T., M.Kom",
        password="dosen123",
        nidn="0512345678",
        bidang_keahlian="Teknologi Informasi",
    )
    raffie = MahasiswaBaru(
        id_pengguna="20250140175",
        nama="Muhammad Raffi Imdad Robbani",
        password="raffi123",
        nim="20250140175",
        kelas="D",
    )
    aldi = MahasiswaBaru(
        id_pengguna="20250140165",
        nama="M Aldi Wahyu Dermawan",
        password="aldi123",
        nim="20250140165",
        kelas="D",
    )
    PENGGUNA.update(
        {dosen.get_id_pengguna(): dosen,
         raffie.get_id_pengguna(): raffie,
         aldi.get_id_pengguna(): aldi}
    )

    TIPS.extend([
        {"judul": "Belajar dari ringkasan, bukan hafalan",
         "isi": "Setelah tiap perkuliahan, buat ringkasan 5-10 menit: rumus, "
                "contoh, dan hal yang belum paham. Ringkasan inilah yang "
                "belakangan dibaca ulang sebelum ujian.",
         "dari": "Dosen Wali"},
        {"judul": "Minta penjelasan ulang dengan kata sendiri",
         "isi": "Kalau dosen menjelaskan terlalu cepat, catat kata kuncinya "
                "lalu ajukan pertanyaan di konsultasi dengan format: "
                "'Saya paham bagian X, tetapi bingung di bagian Y.'",
         "dari": "Dosen Wali"},
        {"judul": "Atur jadwal tugas sejak awal semester",
         "isi": "Buat daftar semua deadline tugas di satu tempat, urutkan "
                "dari yang paling dekat, dan sisihkan blok waktu belajar "
                "setiap hari agar tidak menumpuk.",
         "dari": "Dosen Wali"},
    ])

    # Contoh sesi (KF-02 s.d. KF-04): urgensi dihitung otomatis.
    sesi_raffi = SesiKonsultasi(kode_sesi_baru(), raffie, "2026-12-29", dosen)
    sesi_raffi.set_pengingat_tugas("Tugas PBO: submit Bab IV sebelum pukul 23.59")
    sesi_raffi.tambah_catatan(CatatanKesulitan(
        "Dosen menjelaskan terlalu cepat, materi per kuliah tidak sempat "
        "dicatat semua.", "Metode Mengajar", 4))
    sesi_raffi.tambah_catatan(CatatanKesulitan(
        "Sulit memahami materi rekursi dan abstraction, contohnya terasa "
        "abstrak.", "Pemahaman Materi", 5))
    sesi_raffi.tambah_catatan(CatatanKesulitan(
        "Belum punya referensi belajar sendiri di luar kelas.",
        "Belajar Mandiri", 3))

    sesi_aldi = SesiKonsultasi(kode_sesi_baru(), aldi, "2026-12-30", dosen)
    sesi_aldi.tambah_catatan(CatatanKesulitan(
        "Banyak tugas di awal semester, jadwal belajar belum teratur.",
        "Manajemen Waktu", 3))

    SESI.extend([sesi_raffi, sesi_aldi])

    # Catat contoh ke file hanya sekali (saat file belum ada).
    if not os.path.exists(FILE_DATA):
        for sesi in SESI:
            sesi.simpan_ke_file(FILE_DATA)


# ----------------------------------------------------------------------------
# Pembantu tampilan
# ----------------------------------------------------------------------------
def load_template() -> str:
    with open(TEMPLATE_INDEX, encoding="utf-8") as f:
        return f.read()


def render(konten: str, pesan: str = "", tipe: str = "info",
           pengguna: Pengguna | None = None) -> str:
    if pengguna:
        navigasi = (
            f'<span class="user-chip">{esc(pengguna.get_nama())} '
            f'· {type(pengguna).__name__}</span>'
            '<a class="logout-btn" href="/logout">Keluar</a>'
        )
    else:
        navigasi = ""
    blok_pesan = (
        f'<div class="alert {esc(tipe)}" role="alert">{esc(pesan)}</div>'
        if pesan else ""
    )
    return (
        load_template()
        .replace("{{navigasi_kanan}}", navigasi)
        .replace("{{pesan}}", blok_pesan)
        .replace("{{konten}}", konten)
    )


def badge_urgensi(label: str) -> str:
    return f'<span class="badge {esc(label)}">{esc(label)}</span>'


def badge_status(status: str) -> str:
    kelas = "status dikonfirmasi" if status == "Dikonfirmasi" else "status"
    return f'<span class="badge {kelas}">{esc(status)}</span>'


def opsi_kategori(terpilih: str = "") -> str:
    opsi = ['<option value="">Semua kategori</option>']
    for k in KATEGORI_VALID:
        pilih = " selected" if k == terpilih else ""
        opsi.append(f'<option{pilih}>{esc(k)}</option>')
    return "".join(opsi)


def opsi_sesi(daftar: list[SesiKonsultasi], terpilih: str = "") -> str:
    if not daftar:
        return '<option value="">-- Belum ada sesi --</option>'
    return "".join(
        f'<option value="{esc(s.get_kode_sesi())}"'
        f'{" selected" if s.get_kode_sesi() == terpilih else ""}>'
        f'{esc(s.get_kode_sesi())} · {esc(s.get_tanggal_jadwal())} · '
        f'{esc(s.get_status_jadwal())}</option>'
        for s in daftar
    )


def semua_catatan() -> list[CatatanKesulitan]:
    return [c for sesi in SESI for c in sesi.get_daftar_catatan()]


def catatan_mahasiswa(mahasiswa: MahasiswaBaru) -> list[CatatanKesulitan]:
    return [c for sesi in SESI if sesi.get_mahasiswa() is mahasiswa
            for c in sesi.get_daftar_catatan()]


def sesi_mahasiswa(mahasiswa: MahasiswaBaru) -> list[SesiKonsultasi]:
    return [s for s in SESI if s.get_mahasiswa() is mahasiswa]


def urutkan_urgensi(daftar: list[SesiKonsultasi]) -> list[SesiKonsultasi]:
    def skala_tertinggi(s: SesiKonsultasi) -> int:
        catatan = s.get_daftar_catatan()
        return max((c.get_skala_hambatan() for c in catatan), default=0)
    return sorted(daftar, key=skala_tertinggi, reverse=True)


def kartu_sesi(sesi: SesiKonsultasi, tampilkan_mahasiswa: bool = True) -> str:
    catatan_html = (
        "".join(
            f'<div class="catatan-item" data-cari>'
            f'<span class="judul">{esc(c.get_kode_catatan())} · {esc(c.get_kategori())}</span> '
            f'{badge_urgensi(c.get_urgensi())} '
            f'<span class="hantuan">skala {c.get_skala_hambatan()}/5</span><br>'
            f'{esc(c.get_deskripsi())}</div>'
            for c in sesi.get_daftar_catatan()
        ) or '<p class="empty">Belum ada catatan kesulitan pada sesi ini.</p>'
    )
    solusi_html = (
        f'<div class="solusi-box"><span class="judul">💬 Solusi Dosen Wali:</span><br>'
        f'{esc(sesi.get_solusi_dosen())}</div>'
        if sesi.get_solusi_dosen()
        else '<p class="empty">Solusi dosen: belum ada balasan.</p>'
    )
    meta_mahasiswa = (
        f'<p class="sesi-meta">👩‍🎓 {esc(sesi.get_mahasiswa().get_nama())} '
        f'(NIM {esc(sesi.get_mahasiswa().get_nim())})</p>' if tampilkan_mahasiswa else ""
    )
    return (
        f'<article class="sesi-item" data-cari data-kode="{esc(sesi.get_kode_sesi())}">'
        f'<h3>{esc(sesi.get_kode_sesi())} — {esc(sesi.get_tanggal_jadwal())}</h3>'
        f'<p class="sesi-meta">{badge_status(sesi.get_status_jadwal())} '
        f'{badge_urgensi(sesi.get_urgensi_tertinggi())} '
        f'<span>Urgensi tertinggi sesi ini</span></p>'
        f'{meta_mahasiswa}'
        f'<p class="sesi-meta">🔔 Pengingat tugas: {esc(sesi.get_pengingat_tugas() or "-")}</p>'
        f'{catatan_html}{solusi_html}</article>'
    )


def kartu_tip(tip: dict) -> str:
    return (
        f'<article class="tips-item" data-cari>'
        f'<h3>{esc(tip["judul"])}</h3><p>{esc(tip["isi"])}</p>'
        f'<p class="bantuan">— {esc(tip.get("dari", "Dosen Wali"))}</p></article>'
    )


def bagian_hasil_cari(judul: str, daftar: list[CatatanKesulitan]) -> str:
    if not daftar:
        return (
            '<section class="kartu"><h2>🔎 Hasil Pencarian</h2>'
            '<p class="empty">Tidak ada catatan yang cocok. Coba kata kunci lain.</p>'
            '</section>'
        )
    item = "".join(
        f'<div class="catatan-item" data-cari>'
        f'<span class="judul">{esc(c.get_kode_catatan())} · {esc(c.get_kategori())}</span> '
        f'{badge_urgensi(c.get_urgensi())} <span>skala {c.get_skala_hambatan()}/5</span><br>'
        f'{esc(c.get_deskripsi())}</div>'
        for c in daftar
    )
    return (
        f'<section class="kartu"><h2>🔎 {esc(judul)} '
        f'({len(daftar)} ditemukan)</h2>{item}</section>'
    )


# ----------------------------------------------------------------------------
# Halaman: tamu (login)
# ----------------------------------------------------------------------------
def halaman_tamu(pesan: str = "", tipe: str = "info") -> str:
    kartu_stat = "".join(
        f'<div class="kartu stat"><div class="angka">{esc(v)}</div>'
        f'<div class="label">{esc(l)}</div></div>'
        for v, l in [
            ("76,5%", "mahasiswa baru kesulitan beradaptasi (39 dari 51)"),
            ("88,2%", "merasa materi jauh lebih sulit dari bayangan di SMA/SMK"),
            ("15,7%", "yang berani bertanya langsung ke dosen"),
            ("72,5%", "membutuhkan pengingat jadwal tugas"),
        ]
    )
    demo = "".join(
        f'<tr><td>{esc(u.get_id_pengguna())}</td><td>{esc(u.get_nama())}</td>'
        f'<td><code>{esc(pw)}</code></td>'
        f'<td><button type="button" class="copy-btn" '
        f'data-id="{esc(u.get_id_pengguna())}" data-password="{esc(pw)}">Salin</button></td></tr>'
        for u, pw in [
            (PENGGUNA["DOS001"], "dosen123"),
            (PENGGUNA["20250140175"], "raffi123"),
            (PENGGUNA["20250140165"], "aldi123"),
        ]
    )
    konten = f"""
    <section class="kartu hero">
      <h2>📚 Catat kesulitanmu. Dapatkan pendampingan.</h2>
      <p>Mahasiswa baru mencatat kendala belajarnya dengan skala 1–5, sistem
         langsung menentukan tingkat urgensi, lalu dosen wali memberi solusi
         dan jadwal konsultasi.</p>
      <p><strong>Alur:</strong> Login → Catat Kesulitan (urgensi otomatis) →
         Ajukan Jadwal → Dosen meninjau &amp; memberi solusi → Pantau status.</p>
    </section>
    <section class="grid-4" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:1rem">
      {kartu_stat}
    </section>
    <div class="grid-2">
      <section class="kartu">
        <h2>🔐 Login (KF-01)</h2>
        <p class="bantuan">Masuk dengan ID (NIM / kode dosen) dan password. Role
          dikenali otomatis. Password disamarkan lewat <code>type="password"</code>.</p>
        <form id="form-login" method="post" action="/login">
          <label for="login-id">ID Pengguna</label>
          <input id="login-id" name="id" type="text" autocomplete="username" required>
          <label for="login-password">Password</label>
          <div class="password-wrap">
            <input id="login-password" name="password" type="password"
                   autocomplete="current-password" required>
            <button type="button" class="toggle-password" data-target="login-password" title="Tampilkan password">👁️</button>
          </div>
          <button class="btn" type="submit">Masuk</button>
        </form>
      </section>
      <section class="akun-demo">
        <h2>🧪 Akun Demo (untuk pengujian)</h2>
        <p class="bantuan">Klik <em>Salin</em>, lalu tekan Masuk.</p>
        <table><tr><th>ID</th><th>Nama</th><th>Password</th><th></th></tr>{demo}</table>
        <p class="bantuan" style="margin-top:.7rem">Dosen wali: <strong>DOS001 / dosen123</strong><br>
        Mahasiswa: <strong>20250140175 / raffi123</strong> atau <strong>20250140165 / aldi123</strong></p>
      </section>
    </div>
    <section class="kartu" id="tips">
      <h2>💡 Tips Belajar</h2>
      <div class="grid-3">{''.join(kartu_tip(t) for t in TIPS)}</div>
    </section>
    """
    return render(konten, pesan, tipe, None)


# ----------------------------------------------------------------------------
# Halaman: Mahasiswa Baru
# ----------------------------------------------------------------------------
def halaman_mahasiswa(mhs: MahasiswaBaru, pesan: str = "", tipe: str = "info",
                       hasil_cari: list[CatatanKesulitan] | None = None) -> str:
    sesi_ku = sesi_mahasiswa(mhs)
    form_catatan = f"""
    <section class="kartu mahasiswa">
      <h2>📝 Catat Kesulitan Belajar (KF-02)</h2>
      <p class="bantuan">Sistem akan menentukan urgensi otomatis dari skala yang
        kamu pilih (relasi <em>include</em>: Catat Kesulitan → Tentukan Urgensi).</p>
      <form id="form-catatan" method="post" action="/catatan">
        <label for="kategori">Kategori</label>
        <select id="kategori" name="kategori">{opsi_kategori()}</select>
        <label for="deskripsi">Deskripsi kesulitan</label>
        <textarea id="deskripsi" name="deskripsi" placeholder="Contoh: Dosen menjelaskan terlalu cepat…" required></textarea>
        <label>Skala hambatan (1 = ringan, 5 = sangat berat)</label>
        <div class="radio-skala">
          {''.join(f'<label><input type="radio" name="skala" value="{i}"{" checked" if i == 3 else ""}> {i}</label>' for i in range(1, 6))}
        </div>
        <p class="error-text" id="err-skala"></p>
        <p id="pratinjau-urgensi"></p>
        <button class="btn" type="submit">Simpan Catatan</button>
      </form>
    </section>"""

    form_jadwal = f"""
    <section class="kartu mahasiswa">
      <h2>📅 Ajukan Jadwal Konsultasi (KF-03)</h2>
      <form id="form-jadwal" method="post" action="/jadwal">
        <label for="jadwal-sesi">Pilih sesi</label>
        <select id="jadwal-sesi" name="kode_sesi">{opsi_sesi(sesi_ku)}</select>
        <label for="tanggal">Tanggal konsultasi</label>
        <input id="tanggal" type="date" name="tanggal" required>
        <label for="pengingat">Pengingat jadwal tugas (opsional)</label>
        <textarea id="pengingat" name="pengingat_tugas" placeholder="Contoh: Tugas PBO submit pukul 23.59"></textarea>
        <button class="btn teal" type="submit">Usulkan Jadwal</button>
      </form>
    </section>"""

    form_cari = """
    <section class="kartu mahasiswa">
      <h2>🔎 Cari Catatan &amp; Tips (KF-05)</h2>
      <form method="post" action="/cari">
        <label for="kata">Kata kunci</label>
        <input id="kata" type="text" name="kata_kunci" placeholder="mis. dosen cepat, rekursi, waktu">
        <label for="cari-kategori">Kategori</label>
        <select id="cari-kategori" name="kategori">""" + opsi_kategori() + """
        </select>
        <label for="skala-min">Skala hambatan minimum</label>
        <select id="skala-min" name="skala_min">
          <option value="">Semua skala</option>
          <option value="3">3 ke atas</option>
          <option value="4">4 ke atas</option>
          <option value="5">5 (paling berat)</option>
        </select>
        <button class="btn" type="submit">Cari</button>
      </form>
      <p class="bantuan">Atau ketik pada kolom pencarian langsung di bawah
        untuk menyaring kartu yang sudah tampil tanpa memuat ulang halaman.</p>
      <label for="live-search">Pencarian langsung (JavaScript)</label>
      <input id="live-search" type="text" placeholder="Tulis untuk menyaring sesi &amp; catatan…">
    </section>"""

    riwayat = "".join(kartu_sesi(s, tampilkan_mahasiswa=False)
                      for s in reversed(sesi_ku)) or \
              '<p class="empty">Belum ada riwayat. Catat kesulitan pertamamu di atas.</p>'

    hasil = (bagian_hasil_cari("Hasil Pencarian Catatan Saya", hasil_cari)
             if hasil_cari is not None else "")
    konten = f"""
    {hasil}
    <section class="kartu mahasiswa">
      <h2>👩‍🎓 Halo, {esc(mhs.get_nama())}</h2>
      <p>NIM <strong>{esc(mhs.get_nim())}</strong> · Kelas <strong>{esc(mhs.get_kelas())}</strong></p>
      <p>{esc(mhs.tampilkan_menu())}</p>
    </section>
    {form_catatan}
    {form_jadwal}
    {form_cari}
    <section class="kartu">
      <h2>🗂️ Pantau Status &amp; Solusi / Riwayat Konsultasi (KF-06)</h2>
      {riwayat}
    </section>
    <section class="kartu" id="tips">
      <h2>💡 Tips Belajar dari Dosen Wali</h2>
      <div class="grid-3">{''.join(kartu_tip(t) for t in TIPS)}</div>
    </section>
    """
    return render(konten, pesan, tipe, mhs)


# ----------------------------------------------------------------------------
# Halaman: Dosen Wali
# ----------------------------------------------------------------------------
def halaman_dosen(dosen: DosenWali, pesan: str = "", tipe: str = "info",
                  hasil_cari: list[CatatanKesulitan] | None = None) -> str:
    semua = urutkan_urgensi(SESI)

    form_cari = """
    <section class="kartu dosen">
      <h2>🔎 Cari Catatan &amp; Tips (KF-05)</h2>
      <form method="post" action="/cari">
        <label for="kata">Kata kunci</label>
        <input id="kata" type="text" name="kata_kunci" placeholder="mis. rekursi, Manajemen Waktu, Kritis">
        <label for="cari-kategori">Kategori</label>
        <select id="cari-kategori" name="kategori">""" + opsi_kategori() + """
        </select>
        <label for="urgensi">Urgensi</label>
        <select id="urgensi" name="urgensi">
          <option value="">Semua urgensi</option>
          <option>Rendah</option><option>Sedang</option>
          <option>Tinggi</option><option>Kritis</option>
        </select>
        <button class="btn" type="submit">Cari</button>
      </form>
      <label for="live-search">Pencarian langsung (JavaScript)</label>
      <input id="live-search" type="text" placeholder="Tulis untuk menyaring sesi yang sudah tampil…">
    </section>"""

    form_solusi = f"""
    <section class="kartu dosen">
      <h2>💬 Beri Solusi &amp; Tips Belajar (KF-04)</h2>
      <form id="form-solusi" method="post" action="/solusi">
        <label for="solusi-sesi">Pilih sesi mahasiswa</label>
        <select id="solusi-sesi" name="kode_sesi">{opsi_sesi(semua)}</select>
        <label for="solusi">Solusi / saran untuk mahasiswa</label>
        <textarea id="solusi" name="solusi" placeholder="Tulis arahan belajar, ringkasan materi, atau tips…" required></textarea>
        <button class="btn hijau" type="submit">Kirim Solusi</button>
      </form>
    </section>"""

    menunggu = [s for s in SESI if s.get_status_jadwal() == "Menunggu Konfirmasi"]
    form_konfirmasi = f"""
    <section class="kartu dosen">
      <h2>✅ Konfirmasi Jadwal Konsultasi</h2>
      <form method="post" action="/konfirmasi">
        <label for="konf-sesi">Sesi yang menunggu konfirmasi</label>
        <select id="konf-sesi" name="kode_sesi">{opsi_sesi(menunggu)}</select>
        <button class="btn hijau" type="submit">Konfirmasi Jadwal</button>
      </form>
      <h3 style="margin-top:1.2rem">🔁 Usulkan Jadwal Baru <small>(extend)</small></h3>
      <p class="bantuan">Gunakan bila tanggal usulan mahasiswa tidak dapat dipakai.</p>
      <form id="form-jadwal" method="post" action="/usulkan">
        <label for="usulkan-sesi">Pilih sesi</label>
        <select id="usulkan-sesi" name="kode_sesi">{opsi_sesi(semua)}</select>
        <label for="tanggal-baru">Tanggal baru</label>
        <input id="tanggal-baru" type="date" name="tanggal" required>
        <button class="btn teal" type="submit">Usulkan Jadwal Baru</button>
      </form>
    </section>"""

    form_tip = """
    <section class="kartu dosen">
      <h2>📌 Tambah Tips Belajar</h2>
      <form method="post" action="/tips">
        <label for="judul-tip">Judul tips</label>
        <input id="judul-tip" type="text" name="judul" required>
        <label for="isi-tip">Isi tips</label>
        <textarea id="isi-tip" name="isi" required></textarea>
        <button class="btn" type="submit">Simpan Tips</button>
      </form>
    </section>"""

    daftar = "".join(kartu_sesi(s) for s in semua) or \
             '<p class="empty">Belum ada keluhan mahasiswa.</p>'
    hasil = (bagian_hasil_cari("Hasil Pencarian Catatan", hasil_cari)
             if hasil_cari is not None else "")
    konten = f"""
    {hasil}
    <section class="kartu dosen">
      <h2>👨‍🏫 Halo, {esc(dosen.get_nama())}</h2>
      <p>NIDN <strong>{esc(dosen.get_nidn())}</strong> · Bidang keahlian
         <strong>{esc(dosen.get_bidang_keahlian())}</strong></p>
      <p>{esc(dosen.tampilkan_menu())}</p>
    </section>
    <section class="kartu">
      <h2>📋 Keluhan Terurut dari Urgensi Tertinggi (KF-04)</h2>
      {daftar}
    </section>
    {form_cari}
    {form_solusi}
    {form_konfirmasi}
    {form_tip}
    """
    return render(konten, pesan, tipe, dosen)


# ----------------------------------------------------------------------------
# Handler HTTP
# ----------------------------------------------------------------------------
class KonsulHandler(BaseHTTPRequestHandler):
    """Handler untuk semua rute web lokal (KF-01 s.d. KF-06)."""

    server_version = "KonsulServer/1.0"

    # ---------- Utilitas ----------
    def log_message(self, format, *args):  # noqa: A002 - nama baku BaseHTTPRequestHandler
        print(f"[{self.address_string()}] {format % args}")

    def _kirim_html(self, body: str, status: int = HTTPStatus.OK) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _kirim_file_statis(self, path: str, content_type: str) -> None:
        file_path = os.path.join(STATIC_DIR, os.path.basename(path))
        if not os.path.isfile(file_path):
            self._kirim_html("<h1>404 - File tidak ditemukan</h1>", HTTPStatus.NOT_FOUND)
            return
        with open(file_path, "rb") as f:
            data = f.read()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _cookie_token(self) -> str:
        for bagian in self.headers.get("Cookie", "").split(";"):
            bagian = bagian.strip()
            if bagian.startswith("session="):
                return bagian.split("=", 1)[1]
        return ""

    def _pengguna_saat_ini(self) -> Pengguna | None:
        token = self._cookie_token()
        id_pengguna = SESI_TOKEN.get(token) if token else None
        return PENGGUNA.get(id_pengguna) if id_pengguna else None

    def _parse_form(self) -> dict:
        panjang = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(panjang).decode("utf-8", errors="replace") if panjang else ""
        return parse_qs(raw)

    def _cari_sesi(self, kode: str) -> SesiKonsultasi | None:
        return next((s for s in SESI if s.get_kode_sesi() == kode), None)

    def _simpan(self, sesi: SesiKonsultasi) -> None:
        try:
            sesi.simpan_ke_file(FILE_DATA)
        except OSError as exc:  # file tidak bisa ditulis: jangan jatuhkan server
            print(f"Peringatan: gagal menulis {FILE_DATA}: {exc}")

    # ---------- GET ----------
    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/static/style.css":
            self._kirim_file_statis("style.css", "text/css; charset=utf-8")
            return
        if path == "/static/script.js":
            self._kirim_file_statis("script.js", "application/javascript; charset=utf-8")
            return
        if path == "/logout":
            token = self._cookie_token()
            SESI_TOKEN.pop(token, None)
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", "/")
            self.send_header("Set-Cookie", "session=; Path=/; Max-Age=0")
            self.end_headers()
            return
        if path != "/":
            self._kirim_html("<h1>404 - Halaman tidak ditemukan</h1>", HTTPStatus.NOT_FOUND)
            return

        pengguna = self._pengguna_saat_ini()
        if isinstance(pengguna, MahasiswaBaru):
            self._kirim_html(halaman_mahasiswa(pengguna))
        elif isinstance(pengguna, DosenWali):
            self._kirim_html(halaman_dosen(pengguna))
        else:
            self._kirim_html(halaman_tamu())

    # ---------- POST ----------
    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        form = self._parse_form()
        pengguna = self._pengguna_saat_ini()
        try:
            if path == "/login":
                self._proses_login(form)
            elif path == "/catatan":
                self._proses_catatan(pengguna, form)
            elif path == "/jadwal":
                self._proses_jadwal(pengguna, form)
            elif path == "/cari":
                self._proses_cari(pengguna, form)
            elif path == "/solusi":
                self._proses_solusi(pengguna, form)
            elif path == "/konfirmasi":
                self._proses_konfirmasi(pengguna, form)
            elif path == "/usulkan":
                self._proses_usulkan(pengguna, form)
            elif path == "/tips":
                self._proses_tambah_tip(pengguna, form)
            else:
                self._kirim_html("<h1>404 - Rute tidak ditemukan</h1>", HTTPStatus.NOT_FOUND)
        except ValueError as exc:  # validasi model (skala, tanggal, dst.)
            if isinstance(pengguna, MahasiswaBaru):
                self._kirim_html(halaman_mahasiswa(pengguna, str(exc), "gagal"), HTTPStatus.BAD_REQUEST)
            elif isinstance(pengguna, DosenWali):
                self._kirim_html(halaman_dosen(pengguna, str(exc), "gagal"), HTTPStatus.BAD_REQUEST)
            else:
                self._kirim_html(halaman_tamu(str(exc), "gagal"), HTTPStatus.BAD_REQUEST)
        except Exception as exc:  # noqa: BLE001 - handler harus tetap hidup
            print(f"Error pada {path}: {exc!r}")
            self._kirim_html(halaman_tamu("Terjadi kesalahan pada server. Coba lagi.", "gagal"),
                              HTTPStatus.INTERNAL_SERVER_ERROR)

    # ---------- Aksi ----------
    def _proses_login(self, form: dict) -> None:
        id_input = ambil(form, "id")
        pw_input = ambil(form, "password")
        akun = PENGGUNA.get(id_input)
        if akun is not None and akun.login(id_input, pw_input):
            token = secrets.token_hex(16)
            with KUNCI:
                SESI_TOKEN[token] = id_input
            self.send_response(HTTPStatus.OK)
            self.send_header("Set-Cookie", f"session={token}; Path=/; HttpOnly")
            # Kirim halaman sesuai peran (polymorphism tampilkan_menu).
            if isinstance(akun, MahasiswaBaru):
                body = halaman_mahasiswa(akun, "Login berhasil. Selamat datang!", "sukses")
            else:
                body = halaman_dosen(akun, "Login berhasil. Selamat datang!", "sukses")
            data = body.encode("utf-8")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self._kirim_html(
                halaman_tamu("ID atau password salah. Periksa kembali akun demo di bawah.", "gagal"),
                HTTPStatus.UNAUTHORIZED,
            )

    def _proses_catatan(self, pengguna, form: dict) -> None:
        if not isinstance(pengguna, MahasiswaBaru):
            self._kirim_html(halaman_tamu("Silakan login sebagai Mahasiswa Baru dulu.", "gagal"),
                             HTTPStatus.UNAUTHORIZED)
            return
        kategori = ambil(form, "kategori") or "Belajar Mandiri"
        deskripsi = ambil(form, "deskripsi")
        skala = int(ambil(form, "skala", "3"))  # ValueError ditangani do_POST
        if kategori not in KATEGORI_VALID:
            raise ValueError(f"Kategori harus salah satu dari: {', '.join(KATEGORI_VALID)}")
        catatan = CatatanKesulitan(deskripsi, kategori, skala)
        with KUNCI:
            # Pakai sesi terbuka terakhir mahasiswa, atau buat sesi baru.
            sesi = next(
                (s for s in reversed(sesi_mahasiswa(pengguna))
                 if s.get_status_jadwal() == "Menunggu Konfirmasi"
                 and not s.get_solusi_dosen()),
                None,
            )
            dosen = next((u for u in PENGGUNA.values() if isinstance(u, DosenWali)), None)
            if sesi is None:
                sesi = SesiKonsultasi(kode_sesi_baru(), pengguna, dosen_wali=dosen)
                SESI.append(sesi)
            sesi.tambah_catatan(catatan)
            self._simpan(sesi)
        label = sesi.tentukan_urgensi(skala)  # include: Tentukan Urgensi
        self._kirim_html(
            halaman_mahasiswa(
                pengguna,
                f"Catatan {catatan.get_kode_catatan()} tersimpan. "
                f"Urgensi otomatis: {label} (skala {skala}/5).",
                "sukses",
            )
        )

    def _proses_jadwal(self, pengguna, form: dict) -> None:
        if not isinstance(pengguna, MahasiswaBaru):
            self._kirim_html(halaman_tamu("Silakan login sebagai Mahasiswa Baru dulu.", "gagal"),
                             HTTPStatus.UNAUTHORIZED)
            return
        sesi = self._cari_sesi(ambil(form, "kode_sesi"))
        if not sesi or sesi.get_mahasiswa() is not pengguna:
            self._kirim_html(halaman_mahasiswa(pengguna, "Sesi tidak ditemukan.", "gagal"),
                             HTTPStatus.NOT_FOUND)
            return
        sesi.usulkan_jadwal(ambil(form, "tanggal"), ambil(form, "pengingat_tugas"))
        self._simpan(sesi)
        self._kirim_html(halaman_mahasiswa(
            pengguna, f"Jadwal {sesi.get_kode_sesi()} diusulkan untuk "
                      f"{sesi.get_tanggal_jadwal()} dan menunggu konfirmasi dosen.", "sukses"))

    def _proses_cari(self, pengguna, form: dict) -> None:
        kata = ambil(form, "kata_kunci")
        kategori = ambil(form, "kategori") or None
        if isinstance(pengguna, MahasiswaBaru):
            skala_min = ambil(form, "skala_min") or None
            hasil = pengguna.cari_catatan(
                kata, catatan_mahasiswa(pengguna), kategori=kategori,
                skala_min=int(skala_min) if skala_min else None,
            )
            self._kirim_html(halaman_mahasiswa(pengguna, hasil_cari=hasil))
        elif isinstance(pengguna, DosenWali):
            hasil = pengguna.cari_catatan(
                kata, semua_catatan(), kategori=kategori,
                urgensi=ambil(form, "urgensi") or None,
            )
            self._kirim_html(halaman_dosen(pengguna, hasil_cari=hasil))
        else:
            self._kirim_html(halaman_tamu("Silakan login dulu untuk mencari catatan.", "gagal"),
                             HTTPStatus.UNAUTHORIZED)

    def _proses_solusi(self, pengguna, form: dict) -> None:
        if not isinstance(pengguna, DosenWali):
            self._kirim_html(halaman_tamu("Hanya Dosen Wali yang dapat memberi solusi.", "gagal"),
                             HTTPStatus.UNAUTHORIZED)
            return
        sesi = self._cari_sesi(ambil(form, "kode_sesi"))
        solusi = ambil(form, "solusi")
        if not sesi:
            self._kirim_html(halaman_dosen(pengguna, "Sesi tidak ditemukan.", "gagal"),
                             HTTPStatus.NOT_FOUND)
            return
        if not pengguna.beri_solusi(sesi, solusi):
            raise ValueError("Solusi dosen tidak boleh kosong.")
        self._simpan(sesi)
        self._kirim_html(halaman_dosen(
            pengguna, f"Solusi untuk {sesi.get_kode_sesi()} sudah terkirim ke mahasiswa.", "sukses"))

    def _proses_konfirmasi(self, pengguna, form: dict) -> None:
        if not isinstance(pengguna, DosenWali):
            self._kirim_html(halaman_tamu("Hanya Dosen Wali yang dapat mengonfirmasi jadwal.", "gagal"),
                             HTTPStatus.UNAUTHORIZED)
            return
        sesi = self._cari_sesi(ambil(form, "kode_sesi"))
        if not sesi:
            self._kirim_html(halaman_dosen(pengguna, "Sesi tidak ditemukan.", "gagal"),
                             HTTPStatus.NOT_FOUND)
            return
        sesi.konfirmasi_jadwal()  # ValueError bila belum ada tanggal usulan
        self._simpan(sesi)
        self._kirim_html(halaman_dosen(
            pengguna, f"Jadwal {sesi.get_kode_sesi()} pada {sesi.get_tanggal_jadwal()} "
                      "telah dikonfirmasi.", "sukses"))

    def _proses_usulkan(self, pengguna, form: dict) -> None:
        if not isinstance(pengguna, DosenWali):
            self._kirim_html(halaman_tamu("Hanya Dosen Wali yang dapat mengusulkan jadwal baru.", "gagal"),
                             HTTPStatus.UNAUTHORIZED)
            return
        sesi = self._cari_sesi(ambil(form, "kode_sesi"))
        if not sesi:
            self._kirim_html(halaman_dosen(pengguna, "Sesi tidak ditemukan.", "gagal"),
                             HTTPStatus.NOT_FOUND)
            return
        sesi.usulkan_jadwal(ambil(form, "tanggal"))
        self._simpan(sesi)
        self._kirim_html(halaman_dosen(
            pengguna, f"Jadwal baru {sesi.get_kode_sesi()} diusulkan untuk "
                      f"{sesi.get_tanggal_jadwal()} (menunggu konfirmasi).", "sukses"))

    def _proses_tambah_tip(self, pengguna, form: dict) -> None:
        if not isinstance(pengguna, DosenWali):
            self._kirim_html(halaman_tamu("Hanya Dosen Wali yang dapat menambah tips.", "gagal"),
                             HTTPStatus.UNAUTHORIZED)
            return
        judul, isi = ambil(form, "judul"), ambil(form, "isi")
        if not judul or not isi:
            raise ValueError("Judul dan isi tips wajib diisi.")
        with KUNCI:
            TIPS.append({"judul": judul, "isi": isi, "dari": pengguna.get_nama()})
        try:
            with open(FILE_DATA, "a", encoding="utf-8") as f:
                f.write(f"\n[TIPS] {judul} - {isi} ({pengguna.get_nama()})\n")
        except OSError as exc:
            print(f"Peringatan: gagal menulis tips ke {FILE_DATA}: {exc}")
        self._kirim_html(halaman_dosen(pengguna, "Tips belajar berhasil disimpan.", "sukses"))


# ----------------------------------------------------------------------------
# Titik masuk program
# ----------------------------------------------------------------------------
def jalankan_server() -> None:
    buat_data_awal()
    server = ThreadingHTTPServer((HOST, PORT), KonsulHandler)
    print(f"Server berjalan di http://localhost:{PORT}")
    print("Tekan Ctrl+C untuk menghentikan server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")


if __name__ == "__main__":
    jalankan_server()
