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

## Deployment cloud percuma melalui OCI Always Free

GitHub menyimpan source code; GitHub Pages sahaja tidak boleh menjalankan Python dan notebook. Untuk backend cloud tanpa bayaran bulanan, repo ini disediakan untuk Oracle Cloud Infrastructure (OCI) Always Free menggunakan VM Ampere A1. Had free tier yang didokumenkan Oracle ialah jumlah 2 OCPU, 12 GB RAM dan sehingga 200 GB storan block dalam home region. Sumber melebihi had boleh dikenakan bayaran jika akaun dinaik taraf; kekal dalam label Always Free. Ketersediaan VM bergantung pada kapasiti region. OCI boleh meminta kad dan nombor telefon untuk pengesahan akaun, tetapi menyatakan kad tidak dicaj selagi akaun tidak dinaik taraf.

1. Cipta akaun OCI dan pilih home region. Di Compute, cipta VM Ubuntu ARM64 menggunakan shape **VM.Standard.A1.Flex**. Kekalkan penggunaan dalam had Always Free (maksimum 2 OCPU dan 12 GB RAM keseluruhan). Pilih saiz boot volume dalam kuota storan Always Free.
2. Aktifkan public IPv4 dan benarkan trafik masuk TCP **22, 80 dan 443** pada VCN/security list OCI serta firewall VM. Jangan buka port 10000 kepada internet.
3. Arahkan rekod DNS `A` bagi domain atau subdomain tanpa bayaran ke public IPv4 VM. Caddy memerlukan hostname DNS yang berfungsi untuk mengeluarkan HTTPS automatik. Tanpa hostname DNS ini, konfigurasi HTTPS belum lengkap.
4. Pasang Docker Engine bersama Docker Compose plugin pada VM Ubuntu, kemudian clone repo dan masuk ke folder repo:

   ```bash
   git clone https://github.com/Nizams1207/LULCNEW2122026.git
   cd LULCNEW2122026
   cp .env.example .env
   nano .env
   chmod 600 .env
   ```

5. Dalam `.env`, masukkan hostname DNS sebenar, nama pengguna dan kata laluan yang unik. Jangan commit `.env` ke GitHub. Fail itu telah ditambah dalam `.dockerignore`.
6. Bina dan hidupkan backend serta reverse proxy HTTPS:

   ```bash
   docker compose up -d --build
   docker compose ps
   docker compose logs -f
   ```

7. Selepas Caddy memperoleh sijil HTTPS, buka `https://<GEOTERRA_DOMAIN>`. Browser akan meminta nama pengguna dan kata laluan. Fail kajian akan dimuat naik kepada VM untuk pemprosesan; setiap input dihadkan kepada 2 GB. Hasil ZIP boleh dimuat turun ke komputer. Fail kerja dipadam selepas hasil berjaya dimuat turun atau selepas 24 jam.

`compose.yaml` membina aplikasi GeoTerra dan menyimpan fail kerja dalam volume Docker pada boot disk VM. Caddy menerbitkan hanya HTTPS pada port 443 dan mengurus sijil secara automatik. Jangan hantar input kajian ke pelayan sehingga tuan bersetuju dengan penyimpanan dan pemprosesan di cloud.

**Had free tier:** Oracle boleh mengambil semula VM Always Free yang dianggap idle mengikut metrik penggunaan 7 hari; kapasiti A1 juga mungkin tiada di sesetengah region. TensorFlow Linux ARM64 menggunakan binaan CPU yang disediakan pihak ketiga (AWS) dan diedarkan secara *as-is*. Pakej geospatial dan model perlu berjaya dibina pada ARM64 sebelum sistem boleh digunakan; deployment ini belum diuji pada VM OCI.

**Pilihan percuma sepenuhnya:** compute OCI dalam kuota Always Free, GitHub untuk source code, DNS percuma yang menunjuk ke VM dan sijil HTTPS automatik Caddy. Jika domain/subdomain percuma tidak tersedia, hostname HTTPS perlu diperoleh terlebih dahulu. OCI console mesti boleh diakses untuk mencipta VM.

## Pemetaan backend kepada notebook

`backend/processing_template.ipynb` ialah salinan notebook rujukan yang dilampirkan. Untuk setiap kerja, aplikasi membuat salinan runtime notebook dan menggantikan `S2_IMAGE_PATH`, `BOUNDARY_PATH`, `TRAINING_SHP`, `CLASS_FIELD` dan `OUTPUT_FOLDER`. Notebook asal tidak diubah.

Output pipeline disimpan dalam folder berstruktur seperti `01_processed`, `02_samples`, `03_models`, `04_maps`, `05_visualisasi` dan `06_reports`, kemudian dimasukkan ke `Hasil_Pemetaan_Guna_Tanah.zip`.

## Perkara untuk dipertimbangkan

- Latihan lima model dan prediksi penuh raster boleh mengambil masa serta ruang storan yang besar. Aplikasi mengekalkan hanya satu kerja notebook aktif pada satu masa.
- Komponen pemprosesan memerlukan pakej geospatial dan TensorFlow; pemasangan melalui `pip` boleh mengambil masa dan mungkin bergantung pada platform Python.
- Sistem memaparkan medan kelas `macroclass` sebagai lalai. Tukar nama itu jika polygon kajian menggunakan nama kolum lain.
