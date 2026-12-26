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

### Protokol evaluasi manual tahap 7

Untuk format terbaru gunakan [panduan tahap 8](#88-panduan-evaluasi-ulang).

Pilih satu skenario dan satu target per proses. Baca instruksi terminal sebelum mengaktifkan latihan. Jalankan sepuluh percobaan per gesture dan catat jumlah aksi yang diinginkan, aksi salah, aksi ganda serta percobaan tanpa respons. Bandingkan dengan aksi simulasi di layar dan berkas JSON. Satu gerakan kontinu dapat menghasilkan beberapa MOVE, SCROLL atau DRAG_MOVE.

| Kelompok | Argumen skenario | Pemeriksaan manual |
| --- | --- | --- |
| Dasar | diam, kursor, gulir | Nol aksi sebelum aktivasi, arah dan batas layar, respons saat pose berubah |
| Tombol | klik, konflik, seret | Satu hasil per pelepasan sah, nol klik pada konflik atau seret |
| Perintah | presentasi, media, putar | Arah swipe, reset, satu perintah per aksi |
| Kehilangan izin | hilang, dua, mode | Tidak ada gerak lanjutan, tombol dilepas dan perlu aktivasi ulang |
| Darurat | darurat, kamera | Ulangi dengan fokus berpindah dan jendela diminimalkan, periksa status dan tutup perangkat |

Skrip menyimpan agregat waktu inferensi, status keamanan, hitungan aksi simulasi dan penolakan ke `artifacts/evaluation/` bila frame tersedia. Hasil keluar normal berbeda dari penilaian keberhasilan. Setelah meninjau percobaan secara manual, isi `manual_verdict` dengan `lulus` atau `gagal` secara lokal. Nilai awal null menandakan belum dinilai. Simpan catatan tanpa nama, wajah atau gambar. Bandingkan pencahayaan terang dan redup, tangan kiri dan kanan, serta jarak dekat dan jauh. Jika muncul aksi berbahaya, hentikan sesi dan catat urutan gerakan.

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

### Keterbatasan yang dicatat pada akhir tahap 7

- Backend latihan merekam ukuran paket. Keberhasilan simulasi hanya membuktikan alur internal. Efek pada aplikasi tujuan, konflik tombol fisik, waktu henti Windows dan pengiriman parsial perangkat belum diuji.
- Pratinjau mengikuti loop kamera. Saat pembacaan tersendat, pembaruan layar dapat tertunda meskipun watchdog berjalan sendiri. Tombol jeda lokal memerlukan fokus jendela.
- Ambang jarak, stabilisasi, batas jeda 150 ms dan timeout watchdog 300 ms memerlukan kalibrasi pada perangkat sasaran. Belum ada pengukuran akurasi, FPS atau latensi webcam nyata.
- Prioritas tahap 8 adalah memvalidasi jalur darurat, mengukur kesalahan aktivasi dan latensi, lalu merancang antarmuka latihan PySide6/QML berdasarkan hasil tersebut.

# Tahap 8 - Evaluasi mesin latihan

## 8.1 Diagnosis sebelum instrumentasi

### Pengamatan pengguna dari artefak lokal

Inventaris awal mencakup tujuh sesi JSON latihan, satu ringkasan otomatis dan 17 CSV dari pengujian komponen. Berkas sumber tetap lokal. Tiga sesi diam, sesi darurat, kursor dan klik mencatat EMERGENCY_STOP. Satu sesi diam seluruhnya DISABLED. Semua laporan latihan mencatat nol aksi, nol penolakan dan manual_verdict null.

| Skenario | Frame | DISABLED | EMERGENCY_STOP | ARMED | Rerata inferensi |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kursor | 1014 | 383 | 631 | 0 | 20,115 ms |
| Klik | 362 | 65 | 297 | 0 | 19,132 ms |

Pada kedua sesi izin aksi tidak pernah aktif. Mapper memerlukan ARMED dan frame aktivasi netral. Nol penolakan tidak membuktikan bahwa gesture dikenali. JSON versi awal tidak merekam tombol, alasan stop, waktu frame, pose atau batas percobaan. Jumlah frame darurat tidak menunjukkan jumlah kejadian. Label sesi darurat juga tidak membuktikan bahwa hotkey fisik bekerja.

Dua CSV safety_frames terpisah memuat 12.749 frame kamera. Ada 281 baris MANUAL_STOP dan 247 FRAME_TIMEOUT di rangkaian yang juga mencakup EMERGENCY dan FREEZE. Satu jeda mencapai 681,037 ms. Inferensi rata-rata 20,823 ms, p95 23,220 ms dan maksimum 36,752 ms. Alasan tersebut tidak bisa dikaitkan ke sesi JSON kursor atau klik. Dari 140 baris gesture statis, enam berbeda dengan label harapan. Konflik mencakup satu POINTING, dua FIST dan tiga PEACE. Semua perbedaan ini ada di berkas statis pertama yang berisi sampel. Lima CSV dinamis mencakup 115 baris dengan 12 SWIPE_DOWN yang menghasilkan NO_SWIPE.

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


## 8.7 Konflik antara kursor diam dan pinch

### Bukti otomatis

Pada percobaan sintetis, gerak MOVE diikuti tiga frame menunjuk diam dan satu pinch sah. Ketiga jenis klik gagal sebelum perbaikan. Setiap sampel diam menghapus kesiapan meskipun pose dan target filter tetap sama. Ini merupakan temuan terpisah dari sesi lama yang belum mencapai ARMED.

Mapper mempertahankan target selama pose menunjuk tetap stabil, izin sah, semua jarak jari minimal 0,35 dan posisi filter sama. Pinch harus mulai dalam 150 ms sejak MOVE terakhir. Sampel diam tidak memperpanjang batas. Pose lain, jari konflik, titik tidak valid atau kehilangan izin tetap membatalkan kandidat. Uji ulang ketiga klik berhasil dan pengujian negatif target kedaluwarsa, izin hilang serta pose asing tetap menolak klik. Safety controller dan ambang pinch tetap. 675 tes lulus.

### Verifikasi pengguna tertunda

Jeda telunjuk sebelum pinch dan potensi klik salah perlu diukur dengan kamera. Jangan menafsirkan konflik yang direproduksi ini sebagai pemicu darurat pada pengujian lama.

## 8.8 Panduan evaluasi ulang

### Status implementasi dan pengujian otomatis

Versi 2 tersedia untuk mode latihan lokal. Input Windows asli tetap terkunci. Baseline sebelum tahap 8 berjumlah 635 tes. Pengujian akhir mencakup 675 tes lulus, Ruff lint dan format serta pip check. Seluruh pengamatan otomatis memakai simulasi, data lokal terdahulu atau perangkat tiruan. Laporan JSON sesi lama tidak diisi ulang menggunakan nilai perkiraan.

### Protokol untuk pengguna

Gunakan jendela PowerShell di root proyek dengan lingkungan virtual yang sudah dipasang. Jalankan satu perintah, selesaikan sesi dengan Q, lalu lanjut ke target berikutnya. Beri fokus ke jendela video saat memakai tombol lokal.

```powershell
.venv\Scripts\python.exe scripts\core_evaluation.py --help
.venv\Scripts\python.exe scripts\core_evaluation.py kursor
.venv\Scripts\python.exe scripts\core_evaluation.py klik --target PINCH_INDEX
.venv\Scripts\python.exe scripts\core_evaluation.py klik --target PINCH_MIDDLE
.venv\Scripts\python.exe scripts\core_evaluation.py klik --target PINCH_RING
```

1. Pastikan panel latihan terlihat. Bila muncul EMERGENCY_STOP, catat sumber dan lakukan pemeriksaan sebelum menekan R. Reset memulihkan kondisi nonaktif. Tekan E secara terpisah sesudah reset. Kegagalan registrasi pintasan mengizinkan pengujian pengenalan lokal setelah pemulihan eksplisit. Tandai pengujian darurat global belum berhasil bila registrasi gagal.
2. Pilih mode 1 untuk kursor atau klik, 2 untuk presentasi, 3 untuk media. Tekan E sekali. Tunggu sistem melihat satu tangan. Kepalkan sampai WAITING_FOR_RELEASE, lalu buka telapak sampai ARMED. Pertahankan telapak terbuka sejenak. Untuk menguji diam, biarkan DISABLED tanpa menekan E dan tampilkan gerakan tangan selama 30 detik.
3. Untuk kursor, tekan T sebelum menunjuk. Tahan sampai stabil, lalu geser telunjuk. Periksa indikator target dan MOVE. Tekan N setelah gerakan selesai. Periksa arah, deviasi dan loncatan secara manual.
4. Untuk klik, tunjuk dan gerakkan telunjuk sampai MOVE serta CLICK_READY **sebelum T**. Tekan T saat berhenti pada sasaran. Mulai pinch dalam 150 ms sejak MOVE terakhir, tahan sekitar 350 ms lalu buka telapak hingga stabil. Gerakan tambahan di dalam jendela klik akan dihitung sebagai aksi di luar target. Bila fokus keyboard memperlambat transisi, gunakan tangan lain pada tombol T. Tunggu hasil simulasi dan tekan N. Gunakan gerakan penunjuk baru sebelum setiap percobaan berikutnya. Telunjuk, tengah dan manis berarti kiri, kanan dan ganda. Pinch telunjuk panjang memulai seret.
5. Ulangi siklus T dan N sepuluh kali per target. Saat kehilangan tangan atau status tidak aktif, akhiri upaya dengan N agar kegagalannya tercatat. Mulai ulang izin secara sengaja sebelum T berikutnya. Bila laporan mencatat nol percobaan, periksa fokus jendela dan label nomor percobaan.
6. Tekan Q setelah N. Lihat nama berkas yang tercetak di terminal. Perintah di bawah menampilkan ringkasan dan baris percobaan terbaru secara lokal.

```powershell
$laporan = Get-ChildItem artifacts\evaluation -Filter '*Z-*.json' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$sesi = Get-Content -Raw -LiteralPath $laporan.FullName | ConvertFrom-Json
$sesi | Select-Object scenario,trials,successful,failed,unscored,average_fps,emergency_reasons
Import-Csv (Join-Path $laporan.DirectoryName $sesi.trials_csv) | Format-Table trial,expected_gesture,actual_actions,status,response_ms
```

Untuk pilihan target lain, jalankan satu perintah dengan argumen skenario. Terminal menampilkan pilihan yang sah sebelum gerakan. Satu jendela T sampai N mengukur satu target. Pada pengujian swipe, lakukan reset dengan kepalan sesudah N sebelum gerakan berikutnya. Periksa adegan diam, dua tangan, kehilangan tracking, konflik pose dan cabut kamera dengan protokol pada bagian 7.6.

### Membaca JSON dan CSV

| Kolom | Interpretasi |
| --- | --- |
| successful, failed, unscored | Jumlah lulus, gagal dan belum dinilai. INCOMPLETE dan MANUAL_REVIEW dipisahkan. Tanpa T hanya ada header CSV dan statistik sesi. |
| expected_gesture, actual_gesture | Tujuan yang dipilih sebelum tes dan urutan perubahan pose stabil serta event gerak yang teramati. Label kompleks seperti tahan pinch dievaluasi melalui urutan aksi. |
| expected_actions, actual_actions, actions | Target, urutan aksi simulasi dan hitungan asli. Gerakan berkelanjutan berurutan digabung dalam urutan. Periksa hitungan untuk jumlah event. |
| duplicates, false_activations | Kemunculan tambahan aksi diskret yang sama serta aksi terkirim yang tidak sesuai target. Satu aksi bisa memenuhi kedua kriteria. MOVE, SCROLL dan DRAG_MOVE adalah aliran kontinu. Klik ganda yang diminta adalah satu perintah. |
| actions_outside_trials | Aksi di luar T sampai N, termasuk persiapan. Tinjau terpisah dari kesalahan dalam percobaan. |
| activated, activation_path, permitted_frames | Pernah ARMED, transisi keputusan dan jumlah frame berizin. Bila percobaan dimulai sesudah aktivasi, riwayat sebelum T ada pada JSON sesi. |
| controls, mode_frames, mapping_frames | Jumlah kontrol lokal terpilih, mode dan alasan pemetaan. E teramati berarti tombol diterima oleh jendela. Periksa aktivasi sesungguhnya secara terpisah. |
| tracking_losses, selection_frames | Kejadian lepas setelah pelacakan aktif dan distribusi seleksi. NO_HAND sebelum aktivasi tidak sama dengan kehilangan target aktif. |
| stop_events, emergency_reasons, watchdog_reasons | Nomor frame relatif, waktu, alasan sumber, status, jeda dan inferensi saat stop. Satu kondisi terkunci bisa menghasilkan banyak frame. Jika kamera gagal sebelum frame berikut, periksa error dan stop_reasons. |
| average_fps, duration_s, window_s | Laju tangkap rata-rata dan rentang data pada sesi atau percobaan. window_s mencakup jendela tombol sejak T hingga N atau penghentian. |
| inference_ms, frame_gap_ms, capture_to_report_ms | Minimum, rerata, p95 dan maksimum inferensi, selisih waktu tangkap dan umur frame ketika hasil simulasi tersedia. |
| first_action_ms, response_ms | Waktu dari T ke aksi apa pun yang pertama serta ke aksi pertama yang diharapkan. Nilai kosong berarti tidak ada respons yang cocok. |
| capture_to_action_ms, action_latency_ms | Waktu tangkap ke penyelesaian simulasi, digabung atau dipisah menurut jenis aksi. Tidak mengukur reaksi aplikasi Windows. |

Sel terstruktur dalam CSV memakai JSON. Nilai null atau sel waktu kosong harus dikeluarkan dari perhitungan rerata. Nilai nol dapat menjadi hasil yang benar. Periksa kolom versi sebelum menggabungkan ringkasan lama. Tidak ada penyimpanan gambar, video, koordinat atau nama perangkat. Folder hasil diabaikan Git.

### Cara memeriksa sesi tanpa aksi

- Jika DISABLED terus muncul dan kontrol E kosong, fokuskan jendela pratinjau lalu tekan E. Jika E tercatat, periksa transisi sesudahnya, termasuk P atau perpindahan mode.
- Jika EMERGENCY_STOP muncul, catat stop_events sebelum reset. HOTKEY_ERROR berarti jalur pintasan melaporkan galat. GLOBAL_HOTKEY dan SPACE membedakan pintasan global dan penghentian lokal. FRAME_TIMEOUT meminta pemeriksaan jeda frame, pembacaan perangkat serta pemrosesan. Periksa penyebab sumber sebelum menyimpulkan tombol tertentu ditekan.
- Jika belum ARMED, periksa jumlah tangan, label mentah dan stabil saat mengepal serta membuka telapak. Jika izin sudah aktif, periksa NEED_MOVE, CLICK_READY, PINCH_HELD, WAIT_STABLE_RELEASE dan penolakan. Satu hasil ARMING saja belum memberikan izin.
- Sesudah pemulihan, ulangi satu upaya bersih. Jangan menghapus upaya lama yang gagal. Jika pencabutan kamera memutus proses, laporan menyimpan status percobaan terputus bila proses sempat menjalankan blok pembersihan.

### Hasil pengguna dan verifikasi manual tertunda

Hasil lama terpisah pada 8.1. Belum tersedia pasangan JSON dan CSV baru dari pengguna. Perlu pengamatan pada perangkat nyata untuk waktu tangkap dan latensi, akurasi klik, arah gerak, konflik swipe setelah kehilangan tangan, hotkey lintas fokus, pemulihan kamera dan pencabutan izin. Latihan hanya mengirim paket simulasi. Hentikan pengujian jika status darurat tidak merespons. Pengaktifan input fisik memerlukan verifikasi tersendiri setelah pengujian keselamatan pada Windows.


## 9.1 Model profil

CalibrationProfile bersifat tetap dan membatasi kamera, tangan dominan, orientasi, wilayah aktif, layar utama serta waktu UTC. Profil membentuk konfigurasi selektor, pemetaan dan filter bawaan. Pengujian sintetis mencakup kontrak profil dan penolakan data salah. Verifikasi perangkat tertunda.


## 9.2 Kalibrasi terpandu

Setelah pemilihan tangan, setiap titik memerlukan POINTING stabil, minimal sembilan sampel dan 320 ms. Median lima titik menghasilkan area dengan margin lima persen. Jeda, perubahan identitas, ambiguitas atau kehilangan tangan membatalkan rangkaian. Penyimpanan membutuhkan simulasi lalu konfirmasi. Tes memakai landmark buatan tanpa kamera. Pemeriksaan kamera menilai geometri dan penempatan tangan, bukan kualitas cahaya perangkat.


## 9.3 Sensitivitas dan penghalusan

Kurva sensitivitas 0,5 sampai 2,0 mempertahankan titik tengah dan tepi. Konstanta waktu 20 sampai 200 ms memakai batas kecepatan, zona diam dan jeda filter lama. Rotasi diterapkan sebelum pencerminan. Filter menghapus riwayat saat konfigurasi berubah atau posisi tidak sah. Uji sintetis mencakup empat orientasi, dua kondisi mirror dan konfigurasi batas. Verifikasi manual tertunda.


## 9.4 Penyimpanan SQLite

Profil dan pilihan aktif memakai transaksi SQLite, migrasi basis data 1 ke 2 dan validasi profil saat pemuatan. Profil default terlindungi. Pemulihan eksplisit mengarantina data rusak, versi lebih baru ditolak. Database pengguna berada di LOCALAPPDATA/KlikAngin. Pengujian memakai tmp_path, tanpa menulis database pengguna.


## 9.5 Integrasi sesi latihan

Profil tersimpan memasok preferensi tangan, orientasi, wilayah dan filter kursor serta seret. Profil eksplisit menolak perubahan label tangan. Perubahan profil menutup izin, melepas seret melalui dispatcher dan mengganti seluruh pengenal beserta history. Sesi baru wajib melalui aktivasi penuh. Kamera berbeda memerlukan pembukaan baru. Tanpa basis data, jalur latihan sebelumnya tetap tersedia. Tes sintetis memeriksa kedua arah, identitas, penghentian saat seret dan kegagalan pemulihan. Input Windows tetap terkunci.


## 9.6 Pratinjau latihan

scripts/calibration_preview.py menampilkan landmark, area masukan, status pengambilan, label tangan dan panel simulasi. Tiga sasaran memerlukan dwell, C mengonfirmasi, S menyimpan, R mengulang dan Q membatalkan. Tidak ada backend input atau kontrol OS. Status interaksi terpisah dari OpenCV. Perangkat tiruan menguji pembatalan dan penutupan, pengukuran webcam tetap ditunda.


## 9.7 Regresi otomatis

Uji landmark sintetis mengalir dari lima titik ke tiga sasaran bertahan, penyimpanan di direktori sementara dan CoreEngine nonaktif dengan backend latihan. Regresi juga menguji semua kombinasi rotasi dan cermin pada overlay, transaksi gagal, rollback migrasi, sampel cacat, interupsi dan pembatalan. Kasus nilai kedalaman integer sangat besar sebelumnya menyebabkan OverflowError, kini ditolak sebelum konversi. 803 tes otomatis lokal lulus. Pengukuran manual ditunda.
