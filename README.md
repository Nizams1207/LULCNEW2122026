# GeoTerra — Sistem Pemetaan Guna Tanah

Aplikasi web GeoTerra menerima tiga input kajian, menjalankan notebook yang dibekalkan sebagai pipeline, kemudian membungkus semua output ke dalam satu fail ZIP. Aplikasi boleh dijalankan pada komputer sendiri atau dihoskan sebagai aplikasi web.

## Aliran penggunaan

1. Pilih polygon latihan, polygon sempadan dan komposit Sentinel‑2.
2. Semak nama medan kelas polygon latihan. Nilai lalai ialah `macroclass`.
3. Pilih folder destinasi pada komputer.
4. Tekan **Mula pemprosesan**. Aplikasi akan memaparkan kemajuan sel notebook.
5. Pakej ZIP akan disimpan ke folder destinasi.

Dalam mod lokal, backend hanya mendengar pada `127.0.0.1` dan input tidak dihantar ke pelayan awan. Dalam mod cloud, fail input dihantar kepada server untuk diproses. Selepas selesai, hasil ZIP boleh disimpan melalui browser ke folder komputer yang dipilih.

## Format input

- **Polygon latihan:** Shapefile yang dibungkus sebagai ZIP (mesti mengandungi satu `.shp` beserta fail sampingan seperti `.shx`, `.dbf` dan `.prj`), GeoPackage `.gpkg` atau GeoJSON.
- **Polygon sempadan:** Format yang sama seperti polygon latihan.
- **Sentinel‑2:** Raster komposit multispektral GeoTIFF (`.tif` atau `.tiff`). Notebook menggunakan label band asal untuk mencari B3, B5, B8, B8A dan B11.
- Medan kelas latihan perlu wujud dalam polygon. Notebook asal menggunakan kod kelas angka 1 hingga 6 untuk Padi, Binaan, Hutan, Kelapa Sawit, Kawasan Lapang dan Badan Air.

## Pemasangan pada Windows

Pasang Python 3.11 64-bit. Klik `setup_windows.bat` sekali untuk memasang environment dan pakej, kemudian klik `run_windows.bat` untuk membuka aplikasi. Alternatifnya, jalankan arahan ini dalam PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m ipykernel install --user --name geoterra --display-name "GeoTerra Python"
python app.py
```

Buka `http://127.0.0.1:8765` dalam Chrome atau Edge. TensorFlow pada Windows menggunakan CPU secara lalai; pemprosesan lima model dan raster besar mungkin mengambil masa. Pakej TensorFlow untuk Windows CPU disediakan melalui binaan Intel, manakala GPU native Windows tidak disokong oleh keluaran TensorFlow selepas 2.10.

## Pemasangan pada macOS / Linux

Pasang Python 3.11. Jalankan `bash setup_mac_linux.sh` sekali dan selepas pemasangan gunakan `bash run_mac_linux.sh`. Alternatifnya, jalankan arahan ini:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m ipykernel install --user --name geoterra --display-name "GeoTerra Python"
python app.py
```

Buka `http://127.0.0.1:8765` dalam Chrome atau Edge. Aplikasi meminta akses folder hanya selepas pengguna menekan **Pilih folder**. Jika browser tidak menyokong pemilihan folder, hasil ZIP dimuat turun melalui fungsi muat turun browser.

## Deployment cloud melalui GitHub dan Render

GitHub menyimpan source code. Untuk menjalankan Python dan notebook, gunakan web service pada host seperti Render; GitHub Pages sendiri hanya menghoskan laman statik.

1. Pastikan `Dockerfile` berada di root repository GitHub.
2. Dalam Render, pilih **New → Web Service**, sambungkan repository `Nizams1207/LULCNEW2122026`, dan pilih runtime **Docker**.
3. Pilih pelan berbayar dengan RAM yang mencukupi untuk raster dan latihan model. Pelan percuma tidak mempunyai persistent disk dan RAM-nya rendah untuk pipeline ini.
4. Tambah persistent disk pada path `/var/data`. Saiz disk perlu menampung fail input dan hasil sementara; 20 GB ialah titik mula, tambah jika fail Sentinel-2 besar.
5. Tetapkan environment variables berikut. Masukkan kata laluan sebagai secret dan jangan commit nilainya ke GitHub.

   ```text
   GEOTERRA_MODE=cloud
   GEOTERRA_AUTH_USERNAME=<nama pengguna pilihan>
   GEOTERRA_AUTH_PASSWORD=<kata laluan panjang dan unik>
   LANDUSE_JOBS_DIR=/var/data/jobs
   GEOTERRA_MAX_UPLOAD_BYTES=2147483648
   ```

6. Tetapkan health check path kepada `/api/health`, kemudian deploy. Render boleh deploy semula apabila perubahan ditolak ke branch yang disambungkan.
7. Buka URL HTTPS yang diberikan Render. Browser akan meminta nama pengguna dan kata laluan. Pilih folder hasil; setiap fail input boleh sehingga 2 GB secara lalai.

Gunakan satu instance kerana status kerja disimpan dalam memori proses. Fail kerja dipadam apabila hasil berjaya disalin ke komputer, atau selepas 24 jam jika kerja tertinggal. Muat naik data kajian hanya jika tuan bersetuju ia diproses pada server cloud.

## Pemetaan backend kepada notebook

`backend/processing_template.ipynb` ialah salinan notebook rujukan yang dilampirkan. Untuk setiap kerja, aplikasi membuat salinan runtime notebook dan menggantikan `S2_IMAGE_PATH`, `BOUNDARY_PATH`, `TRAINING_SHP`, `CLASS_FIELD` dan `OUTPUT_FOLDER`. Notebook asal tidak diubah.

Output pipeline disimpan dalam folder berstruktur seperti `01_processed`, `02_samples`, `03_models`, `04_maps`, `05_visualisasi` dan `06_reports`, kemudian dimasukkan ke `Hasil_Pemetaan_Guna_Tanah.zip`.

## Perkara untuk dipertimbangkan

- Latihan lima model dan prediksi penuh raster boleh mengambil masa serta ruang storan yang besar. Aplikasi mengekalkan hanya satu kerja notebook aktif pada satu masa.
- Komponen pemprosesan memerlukan pakej geospatial dan TensorFlow; pemasangan melalui `pip` boleh mengambil masa dan mungkin bergantung pada platform Python.
- Sistem memaparkan medan kelas `macroclass` sebagai lalai. Tukar nama itu jika polygon kajian menggunakan nama kolum lain.
