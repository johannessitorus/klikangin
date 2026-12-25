# Progres pengembangan KlikAngin

## 6.7.9A — Mode kontrol dan swipe

Baseline lokal mencakup 522 tes sebelumnya dan 36 tes pemetaan. Mapper menerima swipe horizontal untuk slide dan trek, serta vertikal untuk volume di mode Media. Pointer mengabaikan swipe. Pergantian mode memerlukan aktivasi ulang. Jeda antaraksi minimal 350 ms. Validasi tipe status seleksi memiliki tes regresi. Pengujian perangkat masih tertunda.


## 6.7.9B

POINTING memakai telunjuk mentah dengan satu pencerminan, wilayah aktif dan peredam gerak. PEACE memakai perpindahan telapak. Sampel pertama menjadi acuan. 560 tes lulus.


## 6.7.9C

Telunjuk, tengah dan manis memicu klik kiri, kanan dan ganda setelah 120 hingga kurang dari 550 ms. Target wajib berasal dari gerak sebelumnya. Ambiguitas membatalkan klik. 567 tes lulus.


## 6.7.9D

Tahan telunjuk 550 ms untuk memulai seret relatif. Pose yang bertentangan membatalkan seret. Pelepasan tombol dan pemulihan diuji di MouseController. 571 tes lulus.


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

Jalankan python scripts/core_prototype.py dari .venv. E mengaktifkan pengenalan latihan, 1?3 memilih mode, P menjeda, spasi menghentikan, R mereset, Q keluar. Diagnostik dan kontrol diuji tanpa kamera. 598 tes lulus.


## 7.5

Uji frame sintetis menemukan kepalan reset yang ikut memicu play/pause dan pelepasan seret yang selalu dianggap batal selama stabilisasi. Pengunci swipe kini menunggu kepalan stabil, dan transisi pelepasan eksplisit hanya bisa mengangkat tombol seret. Frame terlambat memutus sesi. Skenario mencakup landmark sintetis tanpa penggantian ekstraksi, konflik pose, mode, kegagalan pengiriman dan pemulihan. 631 tes lulus.
