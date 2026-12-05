# Pengurusan Tugas Guru dan Dashboard Harian — 5 Disember 2026

Status: DALAM SEMAKAN / HOLD untuk produksi sehingga CI, migrasi dan ujian akaun sebenar lulus.

- Dashboard menggunakan jadual dan kemajuan PdP daripada API RPH Pantas, rekod e-RPH (jika aktif), bilangan rekod PBD dan tugas yang sebenar. Data yang belum boleh disahkan dipaparkan sebagai —.
- Tugas Guru: sembilan jenis templat (RPH ganti manual, intervensi, laporan, minit mesyuarat, kertas kerja, takwim, panitia, kokurikulum, sijil pukal). e-RPH menggunakan sistem asal, bukan rekod berganda. Dokumen Word dijana daripada input guru; tiada dakwaan sumber kurikulum disahkan untuk RPH ganti.
- Rekod guru diasingkan melalui sesi disahkan, penapis pemilik pada server, RLS tanpa grant kepada anon/authenticated, periksa Origin, versi optimistik, had panjang data. Tiada data bayaran, kredit, jadual atau PBD diubah. Rekod siswa guna kod ringkas jika sesuai.
- Dashboard menggantikan Panduan sebagai tab pertama selepas log masuk; Panduan masih boleh dipilih. Menu sedia ada dan kaedah kelayakan RPH/RPT kekal.
- Ujian unit: sembilan jenis Word, pengasingan pemilik, akses tanpa login, konflik versi, penolakan Origin, validasi, injeksi shell serta penapis. JavaScript: node --check.
- Belum disahkan: visual dokumen Word, pengujian UI menggunakan pelayar berlogin, penyimpanan produksi. Jangan tandakan LIVE sehingga bukti tersedia.

- Migrasi Supabase produksi disahkan: RLS aktif; anon/authenticated tiada SELECT; service_role SELECT/INSERT/UPDATE; jadual kosong. CI commit pertama lulus, ujian browser simulasi ditambah.

- Pemilik mengesahkan Dashboard untuk semua akaun dan modul tugas (termasuk e-RPH) untuk Rakan Pembangun/pelanggan aktif sahaja. Server menggunakan kelayakan sedia ada tanpa mendebit kuota RPH. Ujian pelayar simulasi commit terdahulu lulus; ujian akhir dikemas kini bagi akses berbayar. e-RPH produksi masih OFF, jadualnya kosong dan RLS/grant pelayan disahkan. Aktifkan flag hanya selepas kod semakan akses diterbitkan.
