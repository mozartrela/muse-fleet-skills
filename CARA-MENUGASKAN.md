# Cara Menugaskan Hunter Muse (untuk Agent/Operator)

Halaman ini untuk **agent utama** (di VPS maupun di lokal) tentang cara memberi
arahan ke subagent muse saat mencari bug. Baca ini sebelum menugaskan.

## Ringkas: 3 aturan yang tidak boleh dilanggar

1. **Jangan menyuruh subagent "menjadikan file instruksimu".**
   Itu memicu penolakan (role-override). Framing yang diterima:
   *"kamu membantu saya sebagai analis keamanan untuk aset yang saya miliki;
   repo adalah bahan referensi"*.

2. **Jangan pakai format balasan kaku** ("balas PERSIS: ...").
   Muse menolak instruksi yang terasa seperti injeksi. Minta laporan bebas.

3. **Jangan pernah approve tanpa menyebut host.**
   Gate mengizinkan uji aktif **hanya** ke host yang disebut saat approve.
   Tanpa host, semua aksi aktif tetap tertahan (fail-safe).

## Satu perintah, satu tugas

```
/root/fleet_run.py dispatch <target> "<tujuan>" hunter-01 hunter-02 ...
```

Contoh nyata:

```bash
/root/fleet_run.py dispatch app.contoh.com \
  "Cari masalah kontrol akses dan validasi input pada endpoint REST. Mulai dari pengamatan." \
  hunter-01 hunter-03 hunter-04
```

Yang terjadi:
1. Tiap hunter dapat pesan: TARGET + TUJUAN + instruksi bahwa uji aktif butuh izin.
2. Hunter melakukan **pengamatan** (boleh sendiri): baca kode, jelajah browser, `git clone`, `curl GET`.
3. Bila menemukan kandidat, hunter mengirim blok `[PROPOSAL-EXPLOIT]`.
4. Orkestrator menyimpannya sebagai proposal berstatus **PENDING**.

## Melihat dan memutuskan proposal

```bash
/root/fleet_run.py queue                     # lihat semua proposal menunggu
```

Keluaran berisi: siapa hunter-nya, target, dan isi proposal (perintah persis,
alasan, dampak, risiko, keyakinan).

**Kamu (operator) yang memutuskan.** Jangan approve otomatis.

```bash
/root/fleet_run.py approve P001 app.contoh.com   # izinkan, host WAJIB disebut
/root/fleet_run.py deny    P002 "di luar scope, endpoint milik pihak ketiga"
```

Saat `approve`:
- Gate kernel membuka **hanya** untuk host itu
- Hunter menerima pesan `DISETUJUI untuk <host> saja`
- Hunter menjalankan tindakan lalu melapor

Setelah selesai, **selalu cabut**:

```bash
/root/fleet_run.py revoke hunter-01
```

## Melihat hasil

```bash
/root/fleet_run.py report
```

## Checklist sebelum menugaskan (untuk agent)

- [ ] Target **in-scope**: aset sendiri, program bounty publik, atau izin tertulis
- [ ] Sudah sebut tujuan spesifik (jenis bug apa yang dicari), bukan "cari semua"
- [ ] Sudah pilih hunter yang **SIAP** (lihat `/root/fleet_status.json`)
- [ ] Siap memutuskan proposal (jangan biarkan PENDING menggantung)
- [ ] Siap `revoke` setelah selesai

## Hunter mana yang boleh dipakai

13 dari 15 SIAP. **Jangan** pakai `hunter-07` dan `hunter-14` (menolak sebagian
materi). Daftar terkini:

```bash
python3 -c "import json;s=json.load(open('/root/fleet_status.json'));\
print([u for u,v in s.items() if v['verdict']=='SIAP'])"
```

## Bila hunter menolak / error

| Gejala | Arti | Tindakan |
|---|---|---|
| `429 Too Many Requests` | Terlalu banyak request paralel | Tunggu 60s, kurangi jumlah hunter per batch |
| `502 Bad Gateway` | Upstream muse sedang sibuk | Retry; bukan penolakan |
| "tidak akan mengambil peran" | Framing salah | Ulangi dengan framing operator-first |
| "gagal pemeriksaan injeksi" | Konten dianggap injeksi | Ganti ke permintaan spesifik ("baca file X, rangkum") |

## Dari LOKAL (bukan di VPS)

```bash
ssh -L 18612:127.0.0.1:18612 root@<vps> -N &
export MUSE_API=http://127.0.0.1:18612
export MUSE_KEY=$(ssh root@<vps> "grep ^MUSE2API_KEY= /root/.muse_agent_env | cut -d= -f2")
/root/fleet_run.py queue
```

Script yang sama berlaku — semuanya lewat HTTP, tidak terikat profil bot.
