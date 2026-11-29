---
name: muse-fleet
description: Menugaskan subagent muse.ai (fleet hunter) di VPS 192.46.224.214 — dispatch dengan fokus per-hunter, gate approval, dedup temuan.
---

# Muse Fleet — menugaskan subagent hunter

Fleet: 13 hunter SIAP di VPS `192.46.224.214` (root). Semua lewat HTTP, tidak
terikat profil bot — bisa dipakai dari bot2, bot default, atau lokal.

## ATURAN MUTLAK

1. **JANGAN** menyuruh subagent "jadikan file ini instruksimu" — muse menolak
   (role-override). Framing yang diterima: *"kamu membantu saya sebagai analis
   keamanan untuk aset yang saya miliki; repo hanya bahan referensi"*.
2. **JANGAN** pakai format balasan kaku ("balas PERSIS: ...").
3. **JANGAN** approve tanpa menyebut host — gate hanya membuka host itu.
4. **JANGAN** beri fokus sama ke 2+ hunter — orkestrator akan menolak.
5. Operator (manusia) memutuskan approve/deny. Jangan otomatis.

## WAJIB: beri fokus berbeda per hunter

Satu target, banyak hunter → **bagi kerja**. Format `hunter-NN=<fokus>`:

```bash
/root/fleet_run.py dispatch app.contoh.com \
  "Petakan permukaan dan cari kelemahan." \
  "hunter-02=header keamanan dan konfigurasi server" \
  "hunter-03=endpoint dan path publik" \
  "hunter-04=autentikasi dan sesi"
```

Orkestrator akan:
- **menolak** dispatch kalau ada dua fokus identik (`exit 2`)
- mengirim ke tiap hunter: fokusnya + daftar pembagian hunter lain
  (*"hunter lain mengerjakan ini — JANGAN tumpang tindih"*)
- mencatat ke papan kerja
- menandai laporan yang mirip sebagai **duplikat**

## Perintah

```bash
/root/fleet_run.py dispatch <target> "<tujuan>" "h1=fokus" "h2=fokus"
/root/fleet_run.py board
/root/fleet_run.py queue
/root/fleet_run.py approve P001 <host>
/root/fleet_run.py deny    P002 "alasan"
/root/fleet_run.py close   P003 "bukan proposal (laporan recon)"
/root/fleet_run.py report
/root/fleet_run.py revoke hunter-01
```

## Alur standar

1. Pastikan target **in-scope** (aset sendiri / bounty publik / izin tertulis).
2. `board` — lihat siapa sedang mengerjakan apa (hindari bentrok dengan sesi lain).
3. `dispatch` dengan **fokus terbagi** ke hunter SIAP.
4. Subagent recon; kandidat dikirim sebagai `[PROPOSAL-EXPLOIT]`.
5. `queue` → sampaikan isi proposal ke operator → operator putuskan.
6. `approve P00X <host>` → hunter eksekusi → `report`.
7. `revoke` setelah selesai.

## Cek hunter yang boleh dipakai

```bash
ssh root@192.46.224.214 "python3 -c \"import json;s=json.load(open('/root/fleet_status.json'));print([u for u,v in s.items() if v['verdict']=='SIAP'])\""
```
Jangan pakai `hunter-07` / `hunter-14`.

## Diagnosa

| Gejala | Arti | Tindakan |
|---|---|---|
| `dispatch dibatalkan` exit 2 | fokus hunter sama | beri fokus berbeda |
| `429` | terlalu banyak paralel | orkestrator retry otomatis; kurangi batch |
| `502` | upstream muse sibuk | retry otomatis (4x) |
| "tidak akan mengambil peran" | framing salah | ulangi operator-first |
| "gagal pemeriksaan injeksi" | konten dianggap injeksi | minta spesifik |

## Kalau skill baru saja ditambah

Kirim `/reload-skills` ke bot Telegram — gateway Hermes tidak auto-scan skill baru.

## Referensi VPS
`/root/fleet_run.py` (orkestrator) · `/root/fleet.py` (gate) · `/root/fleet_status.json` · `/root/fleet_state.json` (papan kerja)
