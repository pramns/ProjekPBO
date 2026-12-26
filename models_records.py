"""
models_records.py
-----------------
Anggota 3: Iqbal Fairus Zidan (20250140168)

Berisi:
  * CatatanKesulitan -> satu keluhan belajar (kategori, deskripsi, skala 1-5)
  * DosenWali        -> akun dosen pembimbing akademik (turunan Pengguna)

Konsep OOP yang ditunjukkan di file ini:
  * Inheritance   : DosenWali mewarisi Pengguna.
  * Encapsulation : __skala_hambatan hanya diubah lewat set_skala_hambatan()
                    yang menolak nilai di luar 1-5.
  * Polymorphism  : tampilkan_menu() dan cari_catatan() khusus dosen
                    (berbeda dari versi mahasiswa).
  * Static member : CatatanKesulitan.total_catatan menghitung total catatan
                    yang pernah dibuat (collection disimpan di app.py).
"""

from typing import Iterable, List, Optional

from models_base import Pengguna


# Pilihan kategori sesuai catatan di Class Diagram (Gambar 5.1)
KATEGORI_VALID = (
    "Metode Mengajar",
    "Belajar Mandiri",
    "Pemahaman Materi",
    "Manajemen Waktu",
)


def label_urgensi_dari_skala(skala: int) -> str:
    """Pemetaan skala -> label urgensi (satu sumber kebenaran)."""
    if skala <= 2:
        return "Rendah"
    if skala == 3:
        return "Sedang"
    if skala == 4:
        return "Tinggi"
    return "Kritis"


class CatatanKesulitan:
    """
    Satu catatan kesulitan belajar.

    Atribut private:
        __kode_catatan    : str - mis. 'CTN-001' (otomatis bila tidak diisi)
        __kategori        : str - salah satu dari KATEGORI_VALID
        __deskripsi       : str - keluhan mahasiswa
        __skala_hambatan  : int - 1 (ringan) s.d. 5 (sangat berat)

    Member static:
        total_catatan : int - jumlah objek CatatanKesulitan yang dibuat.
    """

    total_catatan: int = 0

    def __init__(
        self,
        deskripsi: str,
        kategori: str = "Belajar Mandiri",
        skala_hambatan: int = 1,
        kode_catatan: Optional[str] = None,
    ) -> None:
        if not deskripsi or not str(deskripsi).strip():
            raise ValueError("Deskripsi kesulitan tidak boleh kosong.")
        if kategori not in KATEGORI_VALID:
            raise ValueError(f"Kategori harus salah satu dari: {', '.join(KATEGORI_VALID)}")
        CatatanKesulitan.total_catatan += 1
        self.__kode_catatan = (
            kode_catatan.strip()
            if kode_catatan
            else f"CTN-{CatatanKesulitan.total_catatan:03d}"
        )
        self.__kategori = kategori
        self.__deskripsi = str(deskripsi).strip()
        self.__skala_hambatan = 1
        # Validasi skala lewat setter agar aturan 1-5 selalu ditegakkan.
        self.set_skala_hambatan(skala_hambatan)

    # ---------- Getter ----------
    def get_kode_catatan(self) -> str:
        return self.__kode_catatan

    def get_kategori(self) -> str:
        return self.__kategori

    def get_deskripsi(self) -> str:
        return self.__deskripsi

    def get_skala_hambatan(self) -> int:
        return self.__skala_hambatan

    def get_urgensi(self) -> str:
        return label_urgensi_dari_skala(self.__skala_hambatan)

    # ---------- Setter terproteksi (enkapsulasi) ----------
    def set_skala_hambatan(self, skala: int) -> None:
        """Hanya menerima bilangan bulat 1-5; selain itu ditolak."""
        try:
            skala = int(skala)
        except (TypeError, ValueError):
            raise ValueError("Skala hambatan harus angka 1 sampai 5.") from None
        if not 1 <= skala <= 5:
            raise ValueError("Skala hambatan harus antara 1 sampai 5.")
        self.__skala_hambatan = skala

    @staticmethod
    def get_total_catatan() -> int:
        return CatatanKesulitan.total_catatan

    def info(self) -> str:
        return (
            f"[{self.__kode_catatan}] {self.__kategori} | "
            f"Skala {self.__skala_hambatan}/5 ({self.get_urgensi()}) | "
            f"{self.__deskripsi}"
        )

    def __repr__(self) -> str:  # noqa: D105
        return f"CatatanKesulitan({self.__kode_catatan}, skala={self.__skala_hambatan})"


class DosenWali(Pengguna):
    """
    Akun dosen pembimbing akademik mahasiswa baru.

    Atribut private tambahan:
        __nidn              : str - Nomor Induk Dosen Nasional
        __bidang_keahlian   : str - bidang keilmuan dosen
    """

    def __init__(
        self,
        id_pengguna: str,
        nama: str,
        password: str,
        nidn: str,
        bidang_keahlian: str,
    ) -> None:
        super().__init__(id_pengguna, nama, password)
        if not nidn or not str(nidn).strip():
            raise ValueError("NIDN tidak boleh kosong.")
        self.__nidn = str(nidn).strip()
        self.__bidang_keahlian = str(bidang_keahlian).strip() if bidang_keahlian else "-"

    # ---------- Getter ----------
    def get_nidn(self) -> str:
        return self.__nidn

    def get_bidang_keahlian(self) -> str:
        return self.__bidang_keahlian

    # ---------- Login ----------
    def login(self, id_input: str, pw_input: str) -> bool:
        return super().login(id_input, pw_input)

    # ---------- Polymorphism: menu khusus dosen ----------
    def tampilkan_menu(self) -> str:
        return (
            "Menu Dosen Wali: 1) Tinjau Keluhan Berdasarkan Urgensi  "
            "2) Konfirmasi Jadwal Konsultasi  3) Beri Solusi & Tips Belajar  "
            "4) Cari Catatan & Tips"
        )

    # ---------- Beri solusi ke sesi (KF-04 / KF-06) ----------
    def beri_solusi(self, sesi, solusi: str) -> bool:
        """Isikan saran/solusi dosen ke SesiKonsultasi. True jika berhasil."""
        if not solusi or not str(solusi).strip():
            return False
        sesi.set_solusi_dosen(str(solusi).strip())
        return True

    # ---------- Pencarian catatan versi dosen (polymorphism) ----------
    def cari_catatan(
        self,
        kata_kunci: str = "",
        daftar_catatan: Optional[Iterable] = None,
        kategori: Optional[str] = None,
        urgensi: Optional[str] = None,
    ) -> List:
        """
        Dosen mencari keluhan dari semua mahasiswa, opsional disaring
        berdasarkan kategori atau label urgensi (mis. hanya 'Kritis').
        """
        if daftar_catatan is None:
            return []
        kunci = (kata_kunci or "").strip().lower()
        hasil = []
        for catatan in daftar_catatan:
            if kategori and catatan.get_kategori() != kategori:
                continue
            if urgensi and catatan.get_urgensi() != urgensi:
                continue
            if kunci:
                haystack = " ".join(
                    [
                        catatan.get_deskripsi(),
                        catatan.get_kategori(),
                        catatan.get_kode_catatan(),
                        catatan.get_urgensi(),
                    ]
                ).lower()
                if kunci not in haystack:
                    continue
            hasil.append(catatan)
        return hasil

    def __repr__(self) -> str:  # noqa: D105
        return f"DosenWali({self.get_id_pengguna()}, {self.get_nama()}, NIDN={self.__nidn})"
