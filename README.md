# Cek ZeroGPT

Aplikasi lokal untuk memeriksa dokumen Word (`.docx`) di [ZeroGPT](https://www.zerogpt.com/) secara otomatis, lalu menandai kuning kalimat yang dideteksi sebagai tulisan AI.

Proyek ini tidak berafiliasi dengan ZeroGPT.

## Fitur
- Tersedia sebagai jendela aplikasi Windows atau halaman web lokal
- Tarik dan lepas file `.docx`, termasuk isi tabel dan kotak teks
- Teks panjang dipotong per 15.000 karakter
- Skor per bagian, skor gabungan, pratinjau, dan unduhan berkas yang sudah ditandai

## Kebutuhan
Windows, Python 3, dan koneksi internet.

## Pemasangan
1. Unduh atau clone repo ini ke folder tetap.
2. Untuk versi aplikasi, jalankan `pasang.bat`. Pintasan **Cek ZeroGPT** muncul di Desktop.
3. Untuk versi web, jalankan `start.bat`, lalu buka `http://localhost:5000`.

Agar bisa dibuka dari HP di WiFi yang sama: `python app.py --hp`. Tidak ada kata sandi, jadi pakai hanya di jaringan yang dipercaya.

## Pengaturan
Chrome berjalan di luar layar. Untuk menampilkannya, ubah `SEMBUNYI = False` di `app.py`.

## Struktur
| File | Isi |
|---|---|
| `app.py` | Server Flask dan proses pengecekan |
| `app_pc.pyw` | Jendela aplikasi desktop |
| `auto_zerogpt.py` | Otomatisasi ZeroGPT |
| `templates/index.html` | Tampilan |

## Batasan
- Skor detektor AI hanya perkiraan dan bisa salah. Jangan dijadikan bukti tunggal.
- Perubahan pada situs ZeroGPT bisa membuat aplikasi berhenti bekerja.
- Teks dokumen dikirim ke ZeroGPT. Jangan unggah dokumen rahasia.
- Periksa syarat penggunaan ZeroGPT sebelum memakai otomatisasi.
- Berkas yang diunggah tersimpan di folder `hasil/`. Hapus bila tidak diperlukan.
