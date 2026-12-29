# Layout Penyimpanan pada Apache Spark Satu Mesin

Kode, hasil mentah, dan catatan lingkungan untuk artikel *"Pengaruh Layout Penyimpanan pada Apache Spark Satu Mesin
dan Penyebab Lambatnya Partisi Harian"*.

*Code, raw measurements, and environment logs for a study of how file format, compression, and partition layout affect
Apache Spark on a single machine (free Google Colab, 2 vCPU), and why daily partitioning is slow.*

## Isi

| Folder / berkas | Isi |
|---|---|
| `notebook/01_import_dataset.ipynb` | Mengunduh data dari server NYC TLC dan mencatat sumbernya |
| `notebook/02_eksperimen_utama.ipynb` | Eksperimen utama: 13 konfigurasi × 3 query, skala 1 dan 10 bulan |
| `notebook/04_eksperimen_tambahan.ipynb` | Penggabungan file, rincian waktu query, dan skala 5 bulan; memanggil dua skrip di bawah |
| `notebook/uji_ambang.py` | Query yang sama dengan ambang pendaftaran folder 32 dan 10.000 |
| `notebook/uji_batas.py` | Jumlah folder 8–256 (termasuk tepat 32 dan 33), serta data yang urutannya diacak |
| `notebook/03_analisis.ipynb` | Statistik eksperimen utama |
| `notebook/analisis_tambahan.py`, `notebook/gambar_cetak.py` | Statistik eksperimen tambahan dan gambar versi cetak |
| `hasil/eksperimen_*/` | Hasil mentah (`hasil_*.csv`) dan spesifikasi mesin tiap sesi (`spesifikasi_*.json`) |
| `hasil/sumber_data.csv` | URL, tanggal akses, ukuran, SHA-256, dan jumlah baris setiap file data |
| `hasil/analisis/` | Tabel dan gambar hasil analisis |

## Tabel dan gambar di artikel

Nomor pada nama berkas adalah nomor keluaran analisis, bukan nomor di artikel. Semua berkas ada di `hasil/analisis/`.

| Artikel | Berkas |
|---|---|
| Tabel 3 (tulis dan penyimpanan) | `tabel6_tulis_cpu10.csv` |
| Tabel 4 (ukuran efek ANOVA) | `tabel7c_anova_logwaktu.csv` |
| Tabel 5 (penggabungan file) | `tabel8_penggabungan_file.csv` |
| Tabel 6 (uji ambang) | `tabel10_uji_ambang.csv` |
| Tabel 7 (data acak) | `tabel12_data_acak.csv` |
| Gambar 1 (arsitektur) | `gambar1_arsitektur.png`, sumbernya `drawio/gambar1_arsitektur.drawio` |
| Gambar 2 (rasio layout) | `cetak/gambar3.png` |
| Gambar 3 (rincian waktu Q1) | `cetak/gambar5.png` |
| Gambar 4 (jumlah folder) | `cetak/gambar6_kolom.png` |

## Mengulang analisis dari hasil mentah

Tidak memerlukan Spark atau data taksi. Dijalankan dari folder `notebook/`:

```
pip install -r ../requirements.txt
python analisis_tambahan.py ../hasil
```

Buka `03_analisis.ipynb` di Jupyter (`Run all`), lalu:

```
python gambar_cetak.py ../hasil
```

Hasilnya ditulis ulang ke `hasil/analisis/`. Selang kepercayaan bootstrap memakai *seed* tetap.

## Mengulang eksperimen

Eksperimen dijalankan di Google Colab gratis (runtime CPU: 2 vCPU, RAM 12 GiB) dengan PySpark 4.0.1 dan Java 21.0.13.1.

1. Jalankan `01_import_dataset.ipynb`. Data disimpan ke `MyDrive/penelitian-spark/data/` di Google Drive Anda.
2. Salin `uji_ambang.py` dan `uji_batas.py` ke `MyDrive/penelitian-spark/notebook/`.
3. Jalankan `02_eksperimen_utama.ipynb` dengan `SKALA = "10bulan"` (sekitar 3 jam), lalu `"1bulan"` (sekitar 20 menit).
   Untuk mengulang pembanding T4, pilih runtime T4, `RUNTIME = "gpu"`, dan `N_ULANGAN = 3`.
4. Jalankan `04_eksperimen_tambahan.ipynb` (sekitar 5–6 jam).

Hasil disimpan ke Drive setiap satu ulangan selesai, sehingga eksperimen bisa dilanjutkan jika sesi terputus.
Pengecualiannya bagian 10 dan 11 pada notebook 04: keduanya memakai layout yang ditulis di bagian 8, jadi harus dijalankan
di sesi yang sama. Waktu yang Anda peroleh dapat berbeda karena mesin virtual Colab dipakai bersama.

## Kolom hasil mentah

| Kolom | Arti |
|---|---|
| `sesi` | Waktu mulai sesi; cocok dengan nama berkas `spesifikasi_*.json` |
| `ulangan`, `urutan` | Nomor ulangan dan urutan acak di dalam ulangan |
| `layout` | `none` tanpa partisi, `month` per bulan, `day` per hari; akhiran `_gabung` berarti satu file per folder, `none_acak` berarti baris diacak |
| `ambang` | Nilai `spark.sql.sources.parallelPartitionDiscovery.threshold` |
| `query` | `filter` = Q1, `filter_bulan` = Q1b, `filter_hari` = Q1c, `agg` = Q2, `join` = Q3 |
| `detik` | Waktu query, dari membuka data sampai hasil diterima |
| `detik_daftar` | Bagian dari `detik` untuk membuka data, termasuk mendaftar folder dan file |
| `detik_tulis`, `n_file`, `mb` | Waktu tulis, jumlah file, dan ukuran di disk (MiB) |
| `rencana_ms`, `metadata_ms` | Waktu perencanaan query dan waktu metadata menurut metrik Spark |
| `file_dibaca`, `partisi_dibaca`, `mb_file`, `baris_scan`, `n_task` | Metrik pembacaan file menurut Spark |
| `mb_baca`, `mb_disk` | Data yang dibaca proses Spark (MiB): semua pembacaan, dan yang benar-benar dari disk |

## Data

Data perjalanan [NYC TLC Yellow Taxi](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) Januari–Oktober 2026
milik NYC Taxi & Limousine Commission dan tidak disertakan di sini. Notebook 01 mengunduhnya dari sumber resmi;
cocokkan SHA-256-nya dengan `hasil/sumber_data.csv`, karena TLC dapat memperbarui filenya.

## Batas penelitian

Satu dataset, satu jenis mesin (2 vCPU), dan disk lokal. Hasilnya belum tentu berlaku untuk cluster atau *object storage*.
