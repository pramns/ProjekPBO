"""
models_base.py
--------------
Anggota 1: Muhammad Raffi Imdad Robbani (20250140175) - Ketua

Berisi kerangka dasar semua akun:
  * Pengguna            -> abstract class
  * IPenilaianUrgensi   -> interface (ABC dengan method abstrak)

Konsep OOP yang ditunjukkan di file ini:
  * Abstraction   : Pengguna & IPenilaianUrgensi hanya mendefinisikan
                    "apa yang harus ada", detailnya di class turunan.
  * Encapsulation : atribut diawali __ (private) dan hanya diakses lewat
                    getter / setter yang memvalidasi input.
"""

from abc import ABC, abstractmethod


class Pengguna(ABC):
    """
    Cetakan dasar semua akun (MahasiswaBaru dan DosenWali).

    Atribut private:
        __id_pengguna : str  - ID unik (NIM untuk mahasiswa, kode dosen)
        __nama        : str  - nama lengkap
        __password    : str  - hanya bisa diubah lewat set_password()
    """

    def __init__(self, id_pengguna: str, nama: str, password: str) -> None:
        if not id_pengguna or not str(id_pengguna).strip():
            raise ValueError("ID pengguna tidak boleh kosong.")
        if not nama or not str(nama).strip():
            raise ValueError("Nama pengguna tidak boleh kosong.")
        self.__id_pengguna = str(id_pengguna).strip()
        self.__nama = str(nama).strip()
        # Password divalidasi di setter (enkapsulasi), bukan langsung.
        self.__password = ""
        if not self.set_password(password):
            raise ValueError("Password wajib minimal 6 karakter.")

    # ---------- Getter (pintu baca) ----------
    def get_id_pengguna(self) -> str:
        return self.__id_pengguna

    def get_nama(self) -> str:
        return self.__nama

    # ---------- Setter terproteksi ----------
    def set_password(self, password: str) -> bool:
        """
        Ganti password. Hanya diterima jika minimal 6 karakter.
        Mengembalikan True jika berhasil, False jika ditolak.
        """
        if not password or len(password) < 6:
            return False
        self.__password = password
        return True

    # ---------- Cek kredensial (private) ----------
    def __cek_kredensial(self, id_input: str, pw_input: str) -> bool:
        return self.__id_pengguna == id_input and self.__password == pw_input

    # ---------- Login ----------
    def login(self, id_input: str, pw_input: str) -> bool:
        """True jika ID dan password cocok dengan akun ini."""
        return self.__cek_kredensial(str(id_input).strip(), str(pw_input))

    # ---------- Method abstrak (wajib di-override turunan) ----------
    @abstractmethod
    def tampilkan_menu(self) -> str:
        """Teks menu yang berbeda untuk tiap peran (polymorphism)."""
        ...

    def info_akun(self) -> str:
        """Ringkasan akun tanpa menampilkan password."""
        return f"{self.__id_pengguna} | {self.__nama}"


class IPenilaianUrgensi(ABC):
    """
    Interface: aturan standar mengubah skala hambatan (1-5) menjadi
    label urgensi. Class yang mengimplementasikannya wajib menyediakan
    method tentukan_urgensi(). Diimplementasikan oleh SesiKonsultasi.
    """

    @abstractmethod
    def tentukan_urgensi(self, skala: int) -> str:
        """Mengembalikan 'Rendah' / 'Sedang' / 'Tinggi' / 'Kritis'."""
        ...
