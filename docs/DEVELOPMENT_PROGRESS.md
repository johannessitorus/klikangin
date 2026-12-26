# Progres pengembangan KlikAngin

## 6.7.9A — Mode kontrol dan swipe

Baseline lokal mencakup 522 tes sebelumnya dan 36 tes pemetaan. Mapper menerima swipe horizontal untuk slide dan trek, serta vertikal untuk volume di mode Media. Pointer mengabaikan swipe. Pergantian mode memerlukan aktivasi ulang. Jeda antaraksi minimal 350 ms. Validasi tipe status seleksi memiliki tes regresi. Pengujian perangkat masih tertunda.

## 6.7.9B

POINTING memakai telunjuk mentah dengan satu pencerminan, wilayah aktif dan peredam gerak. PEACE memakai perpindahan telapak. Sampel pertama menjadi acuan. 560 tes lulus.

## 6.7.9C

Telunjuk, tengah dan manis memicu klik kiri, kanan dan ganda setelah 120 hingga kurang dari 550 ms. Target wajib berasal dari gerak sebelumnya. Ambiguitas membatalkan klik. 567 tes lulus.

## 6.7.9D

Tahan pinch telunjuk 550 ms untuk memulai seret relatif. Pose yang bertentangan membatalkan seret. Pelepasan tombol dan pemulihan diuji di MouseController. 571 tes lulus.

## 6.7.9E

Mode Media mensyaratkan telapak terbuka sebelum kepalan stabil 650 ms hingga 2 detik, lalu kembali terbuka. Kepalan pertama setelah swipe hanya untuk reset. 575 tes lulus.

## 6.7.10

Dispatcher sinkron tanpa antrean memeriksa generasi, izin, identitas, parameter dan umur di bawah 150 ms. Controller Windows menggunakan backend latihan dengan simulasi pengiriman parsial. Kegagalan mengunci sesi hingga pemulihan eksplisit. 586 tes lulus.

## 7.1

CoreEngine memeriksa identitas frame kamera dan hasil pelacakan. Waktu tangkap monotonik dipakai hingga dispatcher. Tes menggunakan citra kosong dan fitur sintetis untuk aktivasi, gerakan dan kehilangan tangan. 589 tes lulus.

## 7.2

SessionSupervisor menutup model dan kamera saat keluar atau gagal. Kehilangan pelacakan aktif membutuhkan aktivasi baru. Reset darurat kembali ke kondisi nonaktif. 592 tes lulus.

## 7.3

Ctrl+Alt+F10 memakai RegisterHotKey dan PeekMessageW pada thread tersendiri. Watchdog dapat menutup gerbang dan melepas drag tanpa frame baru. Konflik dan penghentian diuji dengan tiruan. 596 tes lulus. Pintasan fisik belum diverifikasi.

## 7.4

Jalankan python scripts/core_prototype.py dari .venv. E mengaktifkan pengenalan latihan, 1 sampai 3 memilih mode, P menjeda, spasi menghentikan, R mereset, Q keluar. Diagnostik dan kontrol diuji tanpa kamera. 598 tes lulus.

## 7.5

Uji frame sintetis menemukan kepalan reset yang ikut memicu play/pause dan pelepasan seret yang selalu dianggap batal selama stabilisasi. Pengunci swipe kini menunggu kepalan stabil, dan transisi pelepasan eksplisit hanya bisa mengangkat tombol seret. Frame terlambat memutus sesi. Skenario mencakup landmark sintetis tanpa penggantian ekstraksi, konflik pose, mode, kegagalan pengiriman dan pemulihan. 631 tes lulus.


## 7.6 Evaluasi dan dokumentasi

Skrip core_evaluation.py menyediakan 14 skenario, keluaran JSON lokal, dan tes penutupan pratinjau dengan perangkat tiruan. Hasil otomatis lokal tersedia di `artifacts/evaluation/automated.json`. Berkas hasil diabaikan Git.

**Implemented.** Tahap 6.7.9B sampai 7.6 tersedia dalam mode latihan lokal pada Windows 11 x64. Semua aksi menuju simulasi. Tampilan webcam memerlukan kamera dan model lokal.

**Automated tests passed.** Baseline setelah 6.7.9A berjumlah 559 tes. Hasil akhir lokal 634 tes lulus, termasuk 49 tes pada gabungan tests/integration dan tests/unit/test_core.py. Ruff dan pip check lulus. Pengujian menggunakan jam terkontrol, perangkat tiruan, observasi sintetis dan backend simulasi. Sebagian tes memasok fitur langsung, satu rangkaian gerakan kursor memakai 21 landmark sintetis hingga ekstraksi dan pengiriman. Waktu inferensi buatan hanya dipakai untuk memeriksa tampilan dan perhitungan laporan.

**Manual verification pending.** Webcam, pencahayaan, latensi, pintasan global fisik dan respons perangkat masih memerlukan pengamatan. **Fully verified** masih tertunda. Distribusi publik memerlukan validasi keselamatan pada perangkat.

### Jalankan latihan

Gunakan PowerShell di direktori proyek, lingkungan Python 3.13 yang sudah dipasang, dan model lokal di `src/klikangin/assets/models/hand_landmarker.task`. Opsi `--model` menerima lokasi berkas lain. Kamera bawaan menggunakan indeks 0. Tutup aplikasi lain yang memegang kamera jika perangkat sedang sibuk.

```powershell
.venv\Scripts\python.exe scripts\core_prototype.py --camera 0
.venv\Scripts\python.exe scripts\core_evaluation.py --help
.venv\Scripts\python.exe scripts\core_evaluation.py klik
```

1. Pilih mode dengan 1, 2 atau 3. Tekan E untuk mengizinkan latihan. Tampilkan satu tangan, kepalkan hingga status menunggu pelepasan, lalu buka telapak hingga ARMED. Pose aktivasi tidak mengirim aksi.
2. Tekan P untuk jeda. Setelah berganti mode atau kehilangan pelacakan, tekan E dan ulangi aktivasi. Status nonaktif memerlukan E agar pengenal mulai memproses tangan.
3. Tekan spasi saat jendela aktif atau uji Ctrl+Alt+F10 secara global untuk menghentikan sesi. Periksa status registrasi pintasan. Jika registrasi gagal, gunakan R hanya untuk latihan lokal. R meminta pemulihan pelepasan dan reset. Jika pemulihan gagal, sesi tetap terkunci.
4. Tekan Q atau Esc untuk menutup model dan kamera. Proses baru dimulai nonaktif.

### Kosakata latihan

| Mode | Gerakan | Hasil simulasi |
| --- | --- | --- |
| Pointer | Telunjuk lurus lalu geser | Kursor bergerak setelah sampel acuan |
| Pointer | Bentuk V lalu bergerak vertikal | Gulir dengan batas interval dan langkah |
| Pointer | Ibu jari bertemu telunjuk, tengah atau manis | Klik kiri, kanan atau ganda sesudah telapak terbuka stabil |
| Pointer | Tahan pinch telunjuk minimal 550 ms, geser lalu buka | Mulai, pindah, akhiri seret tanpa klik |
| Presentasi | Sapu kanan atau kiri | Slide berikutnya atau sebelumnya |
| Media | Sapu kanan atau kiri | Trek berikutnya atau sebelumnya |
| Media | Sapu atas atau bawah | Volume naik atau turun satu langkah |
| Media | Buka telapak, kepalkan stabil 650 ms hingga 2 detik, lalu buka | Putar atau jeda satu kali |

Gerakkan kursor hingga ada MOVE sebelum setiap percobaan klik atau seret. Durasi klik dihitung sejak pinch stabil hingga awal pelepasan, minimal 120 ms dan kurang dari 550 ms. Pertahankan jarak jari lain. Gunakan kepalan singkat yang stabil untuk membuka pengunci setelah swipe, kemudian buka telapak. Kepalan pertama itu khusus reset. Gunakan kepalan terpisah untuk putar atau jeda. Gesture UNKNOWN hanya boleh memicu penghentian atau menunggu konfirmasi.

### Protokol evaluasi manual

Pilih satu skenario per proses. Baca instruksi terminal sebelum mengaktifkan latihan. Jalankan sepuluh percobaan per gesture dan catat jumlah aksi yang diinginkan, aksi salah, aksi ganda serta percobaan tanpa respons. Bandingkan dengan aksi simulasi di layar dan berkas JSON. Satu gerakan kontinu dapat menghasilkan beberapa MOVE, SCROLL atau DRAG_MOVE.

| Kelompok | Argumen skenario | Pemeriksaan manual |
| --- | --- | --- |
| Dasar | diam, kursor, gulir | Nol aksi sebelum aktivasi, arah dan batas layar, respons saat pose berubah |
| Tombol | klik, konflik, seret | Satu hasil per pelepasan sah, nol klik pada konflik atau seret |
| Perintah | presentasi, media, putar | Arah swipe, reset, satu perintah per aksi |
| Kehilangan izin | hilang, dua, mode | Tidak ada gerak lanjutan, tombol dilepas dan perlu aktivasi ulang |
| Darurat | darurat, kamera | Ulangi dengan fokus berpindah dan jendela diminimalkan, periksa status dan tutup perangkat |

Skrip menyimpan agregat waktu inferensi, status keamanan, hitungan aksi simulasi dan penolakan ke `artifacts/evaluation/` bila frame tersedia. Hasil keluar normal berbeda dari penilaian keberhasilan. Setelah meninjau percobaan, isi `manual_verdict` dengan `lulus` atau `gagal` secara lokal. Nilai awal null menandakan belum dinilai. Simpan catatan tanpa nama, wajah atau gambar. Bandingkan pencahayaan terang dan redup, tangan kiri dan kanan, serta jarak dekat dan jauh. Jika muncul aksi berbahaya, hentikan sesi dan catat urutan gerakan.

Uji juga benturan registrasi, penghentian inferensi selama seret, tutup jendela saat aktif, kegagalan membuka model, pencabutan kamera, pemulihan dan restart. Pastikan tidak ada aktivasi otomatis dan tidak ada mouse atau keyboard sungguhan yang bergerak dari latihan. Verifikasi tombol fisik dan pengiriman asli memerlukan pengujian terkontrol terpisah sesudah pintasan darurat lolos pengujian Windows.

### Reproduksi pengujian

```powershell
.venv\Scripts\ruff.exe check src tests scripts --fix
.venv\Scripts\ruff.exe format src tests scripts
.venv\Scripts\ruff.exe check src tests scripts
.venv\Scripts\ruff.exe format --check src tests scripts
.venv\Scripts\python.exe -m pytest tests/integration tests/unit/test_core.py -v
.venv\Scripts\python.exe -m pytest -v
.venv\Scripts\python.exe -m pip check
git status
```

### Keterbatasan dan tahap 8

- Backend latihan merekam ukuran paket. Keberhasilan simulasi hanya membuktikan alur internal. Efek pada aplikasi tujuan, konflik tombol fisik, waktu henti Windows dan pengiriman parsial perangkat belum diuji.
- Pratinjau mengikuti loop kamera. Saat pembacaan tersendat, pembaruan layar dapat tertunda meskipun watchdog berjalan sendiri. Tombol jeda lokal memerlukan fokus jendela.
- Ambang jarak, stabilisasi, batas jeda 150 ms dan timeout watchdog 300 ms memerlukan kalibrasi pada perangkat sasaran. Belum ada pengukuran akurasi, FPS atau latensi webcam nyata.
- Prioritas tahap 8 adalah memvalidasi jalur darurat, mengukur kesalahan aktivasi dan latensi, lalu merancang antarmuka latihan PySide6/QML berdasarkan hasil tersebut.


# Tahap 8 ? Evaluasi mesin latihan

## 8.1 Diagnosis sebelum instrumentasi

### Pengamatan pengguna dari artefak lokal

Inventaris awal mencakup tujuh sesi JSON latihan, satu ringkasan otomatis dan 17 CSV dari pengujian komponen. Berkas sumber tetap lokal. Tiga sesi diam, sesi darurat, kursor dan klik mencatat EMERGENCY_STOP. Satu sesi diam seluruhnya DISABLED. Semua laporan latihan mencatat nol aksi, nol penolakan dan manual_verdict null.

| Skenario | Frame | DISABLED | EMERGENCY_STOP | ARMED | Rerata inferensi |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kursor | 1014 | 383 | 631 | 0 | 20,115 ms |
| Klik | 362 | 65 | 297 | 0 | 19,132 ms |

Pada kedua sesi izin aksi tidak pernah aktif. Mapper memerlukan ARMED dan frame aktivasi netral. Nol penolakan tidak membuktikan bahwa gesture dikenali. JSON versi awal tidak merekam tombol, alasan stop, waktu frame, pose atau batas percobaan. Jumlah frame darurat tidak menunjukkan jumlah kejadian. Label sesi darurat juga tidak membuktikan bahwa hotkey fisik bekerja.

Dua CSV safety_frames terpisah memuat 12.749 frame kamera. Ada 281 baris MANUAL_STOP dan 247 FRAME_TIMEOUT di rangkaian yang juga mencakup EMERGENCY dan FREEZE. Satu jeda mencapai 681,037 ms. Inferensi rata-rata 20,823 ms, p95 23,220 ms dan maksimum 36,752 ms. Alasan tersebut tidak bisa dikaitkan ke sesi JSON kursor atau klik. Dari 140 baris gesture statis, enam berbeda dengan label harapan. Konflik mencakup satu POINTING, dua FIST dan tiga PEACE. Semua perbedaan ini ada di berkas 111237. Lima CSV dinamis mencakup 115 baris dengan 12 SWIPE_DOWN yang menghasilkan NO_SWIPE.

### Pengujian otomatis

FrameReport membawa sumber stop, mode, waktu penyelesaian dan sela tangkap. Pengujian memisahkan kegagalan pintasan, spasi, timeout, tangan hilang dan frame terlambat. Sumber darurat ditahan hingga pemulihan. 638 tes lulus, Ruff dan pip check lulus.

### Verifikasi manual tertunda

Pemicu sesi lama tidak dapat disimpulkan secara retrospektif. Pada sesi baru periksa status registrasi, sumber darurat, status aktivasi dan seleksi tangan sebelum menyimpulkan masalah gesture. Ambang watchdog 300 ms dan jeda 150 ms tetap berlaku.


## 8.2 Metrik sesi

### Pengujian otomatis

640 tes lulus. Jam sintetis mencakup interval duplikat, sesi satu frame, p95 peringkat terdekat serta beberapa frame dalam satu penghentian. Jendela sesi memakai waktu tangkap monotonik pertama hingga laporan terakhir selesai. FPS dihitung dari jumlah interval dibagi rentang waktu tangkap. Nilai tanpa interval valid adalah null. Statistik inferensi mengukur pemanggilan model. Capture-to-action mengukur waktu sejak pengambilan frame pemicu hingga simulasi selesai. Semua latensi menggunakan milidetik.

### Observasi dan verifikasi perangkat

Status mentah, stabil, seleksi, mode, izin, jalur aktivasi dan penyebab penghentian dilaporkan terpisah. Seleksi kosong saat controller dinonaktifkan tidak dihitung sebagai kehilangan tangan. Angka ini belum diukur pada kamera pengguna dengan versi baru.


## 8.3 Percobaan bertanda dan berkas hasil

Satu proses memilih satu target sebelum gerakan. T memulai percobaan, N menutupnya. Ulangi T dan N untuk percobaan berikutnya. Q saat percobaan masih terbuka menghasilkan INCOMPLETE. JSON skema 2 menghubungkan satu sesi dengan CSV satu baris per upaya. Sesi tanpa T mencatat nol upaya. Hasil manual tetap kosong sampai ditinjau. Bingkai, landmark, koordinat, label perangkat dan isi pesan galat tidak ditulis.

### Pengujian otomatis

646 tes lulus. Regresi mencakup percobaan kosong, duplikat klik, gerakan berkelanjutan, target salah, sesi terputus, aksi ditolak dan percobaan tanpa izin. Respons dihitung dari penekanan T sampai aksi target pertama selesai disimulasikan. Durasi ini mencakup waktu penguji memulai gerakan. Pengukuran waktu sejak tangkap frame pemicu dilaporkan terpisah.

### Verifikasi manual tertunda

Status PASS mengukur kontrak simulasi yang teramati. Jalur fisik, ketepatan arah, konflik jari dan penutupan perangkat memerlukan pengamatan. Percobaan tanpa bukti aktivasi tidak mendapat nilai lulus untuk klik atau kursor.


## 8.4 Konflik lintasan setelah tangan hilang

### Data lama dan uji ulang luring

Berkas gesture statis lama memuat POINTING yang pernah dibaca sebagai pinch tengah dan tiga PEACE sebagai pinch manis. Menjalankan pengenal saat ini dengan status perpanjangan jari serta empat jarak yang tersedia menghasilkan 134 kecocokan untuk 134 baris yang memiliki fitur. Ini tidak menguji ulang ekstraksi landmark atau transisi menuju klik. Tidak ada dasar untuk memperbesar toleransi pinch.

Pada CSV dinamis terakhir dengan parameter yang sesuai konfigurasi saat ini, percobaan 19 berlabel DIAGONAL memicu SWIPE_RIGHT. Sesudah kehilangan tangan, rasio sumbu perpindahan awal sekitar 1,74 menjadi 5,33 pada titik akhir. Pemeriksaan titik akhir saja mengizinkan aksi. Pada percobaan 2, tangan hilang di tengah sapuan. Percobaan 10 berisi 89 frame tanpa tangan.

### Pengujian otomatis dan batas temuan

Pengenal memeriksa arah titik antara setelah kehilangan posisi, selama satu jendela pengamatan. Gerakan ambigu dikunci hingga pelepasan. Algoritme mengabaikan jitter di bawah sepertiga jarak aktivasi. Batas izin keselamatan tetap. Putar ulang 115 jejak posisi dan timestamp dengan konfigurasi saat ini memberi 98 kecocokan sebelum dan 99 sesudah perbaikan. Pada 19 jejak terakhir hasil berubah dari 16 menjadi 17 benar. Dua sapuan terlewat tetap belum terdeteksi. Uji ini memakai kembali data diagnosis sehingga tidak mengukur generalisasi pengguna baru. 651 tes otomatis lulus, termasuk arah negatif, kedua sumbu, pelepasan dan jitter.

### Verifikasi tertunda

Ulangi sapuan lurus dan diagonal setelah tangan keluar bidang kamera. Tinjau kesalahan arah dan penolakan yang meningkat di perangkat lambat.


## 8.5 Aktivasi, kursor dan biaya tampilan

### Perubahan yang diuji

Panel memberi petunjuk sesuai fase aktivasi, pose yang belum stabil, kebutuhan MOVE, pinch tertahan serta pembukaan telapak. mapping_frames mencatat jumlah frame per tahap. Ini menjelaskan kasus ketika izin sudah aktif tetapi kursor belum pernah bergerak. Tekan E dan R juga diterima sebagai huruf kapital. E tidak boleh melewati kunci darurat. Pengujian mencakup satu aktivasi penuh, target diam, gerakan, klik, percobaan ulang tanpa MOVE dan kegagalan pintasan dengan perangkat tiruan. Seluruh 654 tes lulus.

### Pengukuran sintetis

Dengan gambar kosong 640 x 480 dan delapan baris diagnostik tetap, lima pengulangan masing-masing 300 pemanggilan setelah pemanasan memberi median waktu render panel 1,095 ms sebelum dan 0,634 ms sesudah perubahan pada lingkungan lokal. Cache dibatasi 48 raster teks tanpa citra kamera. Tes membuktikan teks berulang tidak dirender lagi dan citra kamera selalu diperbarui.

### Verifikasi tertunda

Manfaat cache bergantung pada jumlah baris yang berubah. Ukur FPS, waktu inferensi dan latensi selama gerakan nyata secara terpisah. Uji aktivasi saat fokus aplikasi berpindah serta pelepasan pada pinch yang berdekatan.


## 8.6 Regresi lintas modul dan kualitas hasil

### Bukti otomatis

Simulasi pengamatan berurutan melewati stabilisasi, izin, mapper, pengiriman latihan, batas T dan N, ekspor CSV dan pembacaan kembali JSON. Pengujian memisahkan gerak persiapan di luar percobaan, satu klik kiri dan kegagalan berikutnya karena tangan hilang. Data sintetis ini hanya berada di direktori sementara pengujian.

Sumber pintasan global hanya bisa memenuhi pemicu darurat jika seret masih aktif pada frame sebelumnya, penghentian benar-benar terkunci dan tidak ada pelepasan tertunda. Penghentian lokal dan timeout diuji sebagai kontrol negatif. Galat kamera dan pelacakan saat tidak ada frame berikutnya diteruskan ke kedua berkas tanpa isi pesan dari perangkat. Kontrol yang dipakai dicatat per jendela percobaan. 661 tes lulus di lingkungan lokal.

### Pengamatan pengguna dan uji manual

Belum ada pengamatan pengguna baru setelah instrumentasi. Data perangkat terdahulu dibahas pada bagian 8.1 dan 8.4. Uji cabut kamera dan pintasan lintas fokus membutuhkan perangkat nyata. Tidak ada kesimpulan tentang waktu pengiriman input Windows fisik.
