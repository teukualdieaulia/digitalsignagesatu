<div align="center">
  <h1>📺 Dashboard Informasi & Kegiatan BPMA</h1>
  <p>
    <strong>Sistem Digital Signage & Layar Informasi Interaktif untuk TV Lobi dan Papan Digital Iklan Badan Pengelola Migas Aceh (BPMA).</strong>
  </p>

  <p>
    <img src="https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white" alt="HTML5" />
    <img src="https://img.shields.io/badge/CSS3-1572B6?style=for-the-badge&logo=css3&logoColor=white" alt="CSS3" />
    <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/Display-Digital%20Signage%20%2F%20Smart%20TV-008744?style=for-the-badge" alt="Platform" />
  </p>
</div>

---

## 📖 Tentang Proyek

**Dashboard Informasi & Kegiatan BPMA** adalah antarmuka layar informasi publik (*Digital Signage UI*) berbasis web yang dijalankan melalui server lokal Python (`server.py`). Proyek ini dirancang khusus untuk ditampilkan secara layar penuh (*fullscreen*) pada Smart TV lobi kantor maupun papan digital iklan (*digital display*)[cite: 2].

Aplikasi ini menyajikan informasi kelembagaan secara *real-time*, dinamis, dan mudah dibaca dari jarak pandang layar lebar—mulai dari dokumentasi berita & agenda kegiatan BPMA, jadwal waktu shalat harian wilayah Banda Aceh, pergerakan harga komoditas energi global, kondisi cuaca terkini, hingga *running text* pengumuman resmi[cite: 1, 2].

---

## ✨ Fitur Utama

| Modul / Komponen | Deskripsi Fitur |
| :--- | :--- |
| **📰 Kegiatan & Agenda BPMA** | *Carousel* kartu berita otomatis (dilengkapi indikator progres *slide*) yang menampilkan foto dokumentasi dari `gambar_berita/`, label kategori (`BERITA BPMA`), serta ringkasan agenda kegiatan terkini. |
| **🕌 Jadwal Shalat Kota Banda Aceh** | Menampilkan waktu shalat harian (*Subuh, Syuruk, Dzuhur, Ashar, Maghrib, Isya*) lengkap dengan penanggalan Hijriah dan penanda otomatis waktu shalat berikutnya (`BERIKUTNYA`). |
| **📈 Harga Komoditas Berjangka (*Live*)** | Panel tab interaktif (`Shalat` / `Komoditas`) yang memantau harga komoditas energi dan logam secara langsung (*Tembaga, Minyak Mentah WTI, Minyak Brent, Gas Alam, Emas, Perak*) dengan indikator kenaikan/penurunan warna. |
| **🌤️ Widget Cuaca Banda Aceh** | Menampilkan suhu udara terkini (contoh: `31°C - Hujan`) beserta ikon kondisi cuaca lokal secara *real-time*. |
| **📢 Running Text (*Info Terkini*)** | Pita teks berjalan di bagian bawah layar untuk menyampaikan pengumuman penting, visi misi, maupun informasi publik hulu migas secara berkelanjutan.[cite: 1, 2] |

---

## 🖼️ Pratinjau Antarmuka (*UI Preview*)

### 1. Tampilan Utama (Mode Jadwal Shalat & Berita)
> Tata letak layar penuh (*widescreen*) dengan panel berita kegiatan di sisi kiri serta jadwal shalat dan cuaca di sisi kanan[cite: 2].

### 2. Panel Komoditas Berjangka (*Live Market*)
> Tampilan panel informasi saat beralih ke tab **Komoditas** untuk memantau pergerakan harga minyak mentah, gas alam, dan logam mulia[cite: 1].

---

## 📁 Struktur Direktori Proyek

```text
├── gambar_berita/          # Koleksi aset foto dokumentasi berita & agenda BPMA
├── img/                    # Aset ikon, logo BPMA, dan pratinjau antarmuka (UI)
├── global.css              # Pengaturan variabel warna, tipografi, dan tata letak global
├── style.css               # Styling komponen kartu berita, jadwal shalat, komoditas, & ticker
├── index.html              # Struktur utama antarmuka Dashboard Digital Signage
├── server.py               # Server lokal Python untuk menjalankan dan menyajikan dashboard
└── README.md               # Dokumentasi proyek
```[cite: 3]

---

## 🚀 Cara Menjalankan Proyek

1. **Clone repositori ini:**
   ```bash
   git clone [https://github.com/username-anda/nama-repositori-bpma.git](https://github.com/username-anda/nama-repositori-bpma.git)
   cd nama-repositori-bpma

---

      Dikembangkan dengan ❤️ oleh aledi keren 
