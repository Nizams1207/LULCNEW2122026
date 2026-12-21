# GeoTerra — Sistem Pemetaan Guna Tanah

GeoTerra berjalan pada komputer sendiri. Aplikasi menerima tiga input kajian, menjalankan notebook sebagai pipeline, kemudian membungkus semua output ke dalam satu fail ZIP.

## Aliran penggunaan

1. Pilih polygon latihan, polygon sempadan dan komposit Sentinel‑2.
2. Semak nama medan kelas polygon latihan. Nilai lalai ialah `macroclass`.
3. Pilih folder destinasi pada komputer.
4. Tekan **Mula pemprosesan**. Aplikasi akan memaparkan kemajuan sel notebook.
5. Pakej ZIP akan disimpan ke folder destinasi.

Backend mendengar pada `127.0.0.1`. Polygon latihan, polygon sempadan dan Sentinel‑2 kekal pada komputer tuan; fail tidak dihantar ke server cloud. Hasil ZIP disimpan ke folder tempatan yang dipilih atau dimuat turun melalui browser.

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

## Penggunaan tanpa hosting cloud

GitHub menyimpan kod sumber sahaja; ia tidak menjalankan backend Python. Untuk menggunakan sistem tanpa bayaran hosting atau server, pasang pakej pada komputer sendiri melalui arahan Windows atau macOS/Linux di atas, kemudian buka `http://127.0.0.1:8765`.

Aplikasi meminta akses folder destinasi selepas tuan menekan **Pilih folder**. Input diproses pada komputer yang menjalankan aplikasi. Jangan buka backend ke internet; alamat `127.0.0.1` mengehadkannya kepada komputer sendiri.

## Pemetaan backend kepada notebook

`backend/processing_template.ipynb` ialah salinan notebook rujukan yang dilampirkan. Untuk setiap kerja, aplikasi membuat salinan runtime notebook dan menggantikan `S2_IMAGE_PATH`, `BOUNDARY_PATH`, `TRAINING_SHP`, `CLASS_FIELD` dan `OUTPUT_FOLDER`. Notebook asal tidak diubah.

Output pipeline disimpan dalam folder berstruktur seperti `01_processed`, `02_samples`, `03_models`, `04_maps`, `05_visualisasi` dan `06_reports`, kemudian dimasukkan ke `Hasil_Pemetaan_Guna_Tanah.zip`.

## Perkara untuk dipertimbangkan

- Latihan lima model dan prediksi penuh raster boleh mengambil masa serta ruang storan yang besar. Aplikasi mengekalkan hanya satu kerja notebook aktif pada satu masa.
- Komponen pemprosesan memerlukan pakej geospatial dan TensorFlow; pemasangan melalui `pip` boleh mengambil masa dan mungkin bergantung pada platform Python.
- Sistem memaparkan medan kelas `macroclass` sebagai lalai. Tukar nama itu jika polygon kajian menggunakan nama kolum lain.
