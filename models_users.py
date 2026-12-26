"""
models_users.py
---------------
Anggota 2: M Aldi Wahyu Dermawan (20250140165)

Berisi class MahasiswaBaru (turunan Pengguna) beserta fitur
pencarian catatan kesulitan belajar.

Konsep OOP yang ditunjukkan di file ini:
  * Inheritance   : MahasiswaBaru mewarisi Pengguna (id, nama, password, login).
  * Polymorphism  : tampilkan_menu() dan cari_catatan() di-override dengan
                    perilaku khusus mahasiswa; cari_catatan() juga menerima
                    parameter opsional (simulasi overloading di Python).
"""

from typing import Iterable, List, Optional

from models_base import Pengguna


class MahasiswaBaru(Pengguna):
    """
    Akun mahasiswa semester 1 yang sedang beradaptasi.

    Atribut private tambahan:
        __nim   : str - Nomor Induk Mahasiswa
        __kelas : str - Kelas, mis. 'D'
    """

    def __init__(
        self,
        id_pengguna: str,
        nama: str,
        password: str,
        nim: str,
        kelas: str,
    ) -> None:
        super().__init__(id_pengguna, nama, password)
        if not nim or not str(nim).strip():
            raise ValueError("NIM tidak boleh kosong.")
        self.__nim = str(nim).strip()
        self.__kelas = str(kelas).strip() if kelas else "-"

    # ---------- Getter ----------
    def get_nim(self) -> str:
        return self.__nim

    def get_kelas(self) -> str:
        return self.__kelas

    # ---------- Login (override: tetap memakai cek kredensial induk) ----------
    def login(self, id_input: str, pw_input: str) -> bool:
        return super().login(id_input, pw_input)

    # ---------- Polymorphism: menu khusus mahasiswa ----------
    def tampilkan_menu(self) -> str:
        return (
            "Menu Mahasiswa Baru: 1) Catat Kesulitan Belajar  "
            "2) Ajukan Jadwal Konsultasi  3) Pantau Status & Solusi  "
            "4) Cari Catatan & Tips  5) Lihat Riwayat Konsultasi"
        )

    # ---------- Pencarian catatan (KF-05) ----------
    def cari_catatan(
        self,
        kata_kunci: str = "",
        daftar_catatan: Optional[Iterable] = None,
        kategori: Optional[str] = None,
        skala_min: Optional[int] = None,
    ) -> List:
        """
        Cari catatan berdasarkan kata kunci (di deskripsi/kategori/kode),
        dan opsional disaring kategori dan skala minimum.

        Contoh pemakaian (simulasi overloading):
            mhs.cari_catatan("dosen cepat")                    # kata kunci saja
            mhs.cari_catatan("", daftar, kategori="Manajemen Waktu")
            mhs.cari_catatan("", daftar, skala_min=4)          # yang berat saja
        """
        if daftar_catatan is None:
            return []
        kunci = (kata_kunci or "").strip().lower()
        hasil = []
        for catatan in daftar_catatan:
            if kategori and catatan.get_kategori() != kategori:
                continue
            if skala_min is not None and catatan.get_skala_hambatan() < skala_min:
                continue
            if kunci:
                haystack = " ".join(
                    [
                        catatan.get_deskripsi(),
                        catatan.get_kategori(),
                        catatan.get_kode_catatan(),
                    ]
                ).lower()
                if kunci not in haystack:
                    continue
            hasil.append(catatan)
        return hasil

    def __repr__(self) -> str:  # noqa: D105
        return f"MahasiswaBaru({self.get_id_pengguna()}, {self.get_nama()}, NIM={self.__nim})"
