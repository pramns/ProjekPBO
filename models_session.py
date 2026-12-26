"""
models_session.py
-----------------
Anggota 4: Pramudito Nawa Satria (20250140161)

Berisi class SesiKonsultasi yang menghubungkan MahasiswaBaru,
DosenWali, CatatanKesulitan, jadwal konsultasi, dan solusi dosen.
SesiKonsultasi juga menyimpan data ke file teks lokal
(data_konsultasi_maba.txt) sesuai Batasan Masalah no. 3.

Konsep OOP yang ditunjukkan di file ini:
  * Abstraction / Interface : mengimplementasikan IPenilaianUrgensi
                              (tentukan_urgensi).
  * Encapsulation           : semua atribut private, diubah lewat method.
  * Agregasi                : __daftar_catatan adalah list CatatanKesulitan
                              (sesi 1 : banyak catatan, catatan bisa berdiri sendiri).
  * Exception handling      : ValueError untuk tanggal/skala/solusi tidak valid.
"""

from datetime import datetime
from typing import List, Optional, TYPE_CHECKING

from models_base import IPenilaianUrgensi
from models_records import label_urgensi_dari_skala

if TYPE_CHECKING:  # hanya untuk anotasi, menghindari import melingkar
    from models_records import CatatanKesulitan
    from models_users import MahasiswaBaru
    from models_records import DosenWali


class SesiKonsultasi(IPenilaianUrgensi):
    """
    Satu pengajuan konsultasi mahasiswa ke dosen wali.

    Atribut private:
        __kode_sesi        : str - mis. 'SES-001'
        __tanggal_jadwal   : str - tanggal yang diusulkan/dikonfirmasi
        __status_jadwal    : str - 'Menunggu Konfirmasi' | 'Dikonfirmasi'
        __solusi_dosen     : str - jawaban dosen (kosong sampai dosen menjawab)
        __mahasiswa        : MahasiswaBaru
        __dosen_wali       : DosenWali | None
        __daftar_catatan   : list[CatatanKesulitan]
        __pengingat_tugas  : str - pengingat jadwal tugas (KF-03)
    """

    def __init__(
        self,
        kode_sesi: str,
        mahasiswa: "MahasiswaBaru",
        tanggal_jadwal: str = "Belum dijadwalkan",
        dosen_wali: Optional["DosenWali"] = None,
    ) -> None:
        if not kode_sesi or not str(kode_sesi).strip():
            raise ValueError("Kode sesi tidak boleh kosong.")
        if mahasiswa is None:
            raise ValueError("Sesi konsultasi wajib memiliki mahasiswa.")
        self.__kode_sesi = str(kode_sesi).strip()
        self.__mahasiswa = mahasiswa
        self.__dosen_wali = dosen_wali
        self.__tanggal_jadwal = str(tanggal_jadwal).strip() or "Belum dijadwalkan"
        self.__status_jadwal = "Menunggu Konfirmasi"
        self.__solusi_dosen = ""
        self.__daftar_catatan: List["CatatanKesulitan"] = []
        self.__pengingat_tugas = ""

    # ---------- Getter ----------
    def get_kode_sesi(self) -> str:
        return self.__kode_sesi

    def get_tanggal_jadwal(self) -> str:
        return self.__tanggal_jadwal

    def get_status_jadwal(self) -> str:
        return self.__status_jadwal

    def get_solusi_dosen(self) -> str:
        return self.__solusi_dosen

    def get_mahasiswa(self) -> "MahasiswaBaru":
        return self.__mahasiswa

    def get_dosen_wali(self) -> Optional["DosenWali"]:
        return self.__dosen_wali

    def get_daftar_catatan(self) -> List["CatatanKesulitan"]:
        return list(self.__daftar_catatan)  # salinan, agar list asli terkunci

    def get_pengingat_tugas(self) -> str:
        return self.__pengingat_tugas

    # ---------- Catatan ----------
    def tambah_catatan(self, catatan: "CatatanKesulitan") -> None:
        if catatan is None:
            raise ValueError("Catatan tidak boleh kosong.")
        self.__daftar_catatan.append(catatan)

    # ---------- Jadwal (KF-03) ----------
    def usulkan_jadwal(self, tanggal: str, pengingat_tugas: str = "") -> None:
        """Mahasiswa mengusulkan / mengusulkan ulang tanggal (relasi extend)."""
        if not tanggal or not str(tanggal).strip():
            raise ValueError("Tanggal konsultasi tidak boleh kosong.")
        self.__tanggal_jadwal = str(tanggal).strip()
        if pengingat_tugas:
            self.__pengingat_tugas = str(pengingat_tugas).strip()
        self.__status_jadwal = "Menunggu Konfirmasi"

    def konfirmasi_jadwal(self) -> None:
        """Dosen menyetujui tanggal yang diusulkan mahasiswa."""
        if self.__tanggal_jadwal == "Belum dijadwalkan":
            raise ValueError("Belum ada tanggal yang diusulkan mahasiswa.")
        self.__status_jadwal = "Dikonfirmasi"

    def set_pengingat_tugas(self, pengingat: str) -> None:
        self.__pengingat_tugas = str(pengingat).strip()

    # ---------- Solusi (KF-04) ----------
    def set_solusi_dosen(self, solusi: str) -> None:
        if not solusi or not str(solusi).strip():
            raise ValueError("Solusi dosen tidak boleh kosong.")
        self.__solusi_dosen = str(solusi).strip()

    # ---------- Interface IPenilaianUrgensi ----------
    def tentukan_urgensi(self, skala: int) -> str:
        """Ubah skala 1-5 menjadi label urgensi (include dari Catat Kesulitan)."""
        try:
            skala = int(skala)
        except (TypeError, ValueError):
            raise ValueError("Skala hambatan harus angka 1 sampai 5.") from None
        if not 1 <= skala <= 5:
            raise ValueError("Skala hambatan harus antara 1 sampai 5.")
        return label_urgensi_dari_skala(skala)

    def get_urgensi_tertinggi(self) -> str:
        """Label urgensi dari catatan tersulit di sesi ini ('-' bila kosong)."""
        if not self.__daftar_catatan:
            return "-"
        return self.tentukan_urgensi(
            max(c.get_skala_hambatan() for c in self.__daftar_catatan)
        )

    def ringkasan(self) -> str:
        """Teks ringkas satu sesi untuk riwayat / daftar dosen."""
        dosen = self.__dosen_wali.get_nama() if self.__dosen_wali else "-"
        return (
            f"{self.__kode_sesi} | {self.__mahasiswa.get_nama()} "
            f"(Dosen: {dosen}) | {self.__tanggal_jadwal} | "
            f"Status: {self.__status_jadwal} | "
            f"Urgensi tertinggi: {self.get_urgensi_tertinggi()} | "
            f"Catatan: {len(self.__daftar_catatan)}"
        )

    # ---------- Simpan ke file teks ----------
    def simpan_ke_file(self, nama_file: str = "data_konsultasi_maba.txt") -> str:
        """
        Lampirkan isi sesi ini ke file teks lokal (tanpa database).
        Mengembalikan isi baris yang ditulis. Jika terjadi error I/O,
        exception dibiarkan naik agar app.py bisa menampilkan pesan.
        """
        waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        baris = [
            f"[{waktu}] SESI {self.__kode_sesi}",
            f"  Mahasiswa : {self.__mahasiswa.get_id_pengguna()} - {self.__mahasiswa.get_nama()}",
        ]
        if self.__dosen_wali:
            baris.append(
                f"  Dosen Wali: {self.__dosen_wali.get_id_pengguna()} - {self.__dosen_wali.get_nama()}"
            )
        baris += [
            f"  Jadwal    : {self.__tanggal_jadwal} ({self.__status_jadwal})",
            f"  Pengingat : {self.__pengingat_tugas or '-'}",
            "  Catatan   :",
        ]
        if self.__daftar_catatan:
            for c in self.__daftar_catatan:
                baris.append(f"    - {c.info()}")
        else:
            baris.append("    - (belum ada catatan)")
        baris.append(f"  Solusi    : {self.__solusi_dosen or '(belum ada solusi dosen)'}")
        baris.append("")  # baris kosong sebagai pemisah
        teks = "\n".join(baris)
        with open(nama_file, "a", encoding="utf-8") as file:
            file.write(teks)
        return teks

    def __repr__(self) -> str:  # noqa: D105
        return f"SesiKonsultasi({self.__kode_sesi}, status={self.__status_jadwal})"
