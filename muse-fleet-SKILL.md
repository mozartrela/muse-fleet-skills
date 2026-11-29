---
name: muse-fleet
description: Cari bug multi-engine — muse fleet (13 hunter), native subagent, dan artex. Pemicu setiap kali user menyebut muse / fleet / artex saat meminta pencarian bug, audit target, atau pengujian keamanan.
---

# Cari Bug Multi-Engine (muse · native · artex)

Pemicu skill ini: user menyebut **muse**, **fleet**, **artex**, atau minta
**cari bug / audit target / tes keamanan**. Sekali disebut, langsung gunakan
pembagian tiga engine di bawah — jangan tanya ulang.

## Pembagian tiga engine (WAJIB dipatuhi)

| Engine | Cakupan | Peran | Cara |
|---|---|---|---|
| **muse** (13 hunter) | **LUAS** | banyak sudut sekaligus, recon + kandidat | `fleet_mission.py` |
| **native** (agent utama) | **MENENGAH** | tool asli: nmap/nuclei, curl POST, buktikan PoC | `delegate_task` / tool sendiri |
| **artex** | **SEMPIT — 1 hal saja** | fokus dalam pada satu vektor spesifik | manual via API |

**Aturan pemisahan:**
- artex **hanya 1 hal spesifik** (`--arx "satu hal"`). Lebih dari satu → ditolak.
- muse tidak boleh diberi fokus yang sama dengan topik artex (orkestrator memperingatkan).
- native mengerjakan yang **butuh tool aktif** — bukan mengulang recon muse.

## Satu perintah untuk tiga engine

```bash
/root/venv_xl/bin/python /root/fleet_mission.py mission <target> \
  --arx "<satu hal spesifik untuk artex>" \
  --native "<yang dikerjakan agent utama>" \
  --muse "hunter-01=fokus" "hunter-02=fokus" ...
```

Contoh nyata:
```bash
/root/venv_xl/bin/python /root/fleet_mission.py mission app.contoh.com \
  --arx "Penetapan sesi setelah logout (session fixation)" \
  --native "verifikasi temuan muse dengan nuclei + curl POST" \
  --muse "hunter-01=header keamanan" "hunter-03=autentikasi" "hunter-04=IDOR"
```

Lihat rencana dulu tanpa menjalankan:
```bash
/root/venv_xl/bin/python /root/fleet_mission.py plan <target> --arx "..."
```

Status gabungan:
```bash
/root/venv_xl/bin/python /root/fleet_mission.py status
```

## Kata kunci → tindakan (untuk agent utama)

| User bilang | Kamu lakukan |
|---|---|
| "cari bug di X pakai muse" | mission dengan muse saja |
| "cari bug di X, pakai semua engine" | mission + `--arx` + `--native` + muse |
| "pakai muse dan artex" | mission dengan `--arx` (1 hal) + muse |
| "cari lagi bug di X pakai muse + skill lain + artex" | mission penuh tiga engine |
| "lihat proposal" | `fleet_run.py queue` |
| "setujui P001 untuk X" | `fleet_run.py approve P001 X` (**harus sebut host**) |
| "tolak P002" | `fleet_run.py deny P002 "alasan"` |
| "laporan" | `fleet_run.py report` + `fleet_mission.py status` |

## Alur wajib

1. **Scope**: target harus aset user / bounty publik / izin. Jika ragu, tanya sekali.
2. `plan` dulu → periksa tidak ada tumpang tindih.
3. `mission` → muse dispatch, native dicatat, artex dijadwalkan.
4. muse mengirim `[PROPOSAL-EXPLOIT]` → **user yang memutuskan** approve/deny.
5. `approve P00X <host>` → hunter eksekusi → `report`.
6. `revoke` setelah selesai.

## ATURAN MUTLAK

1. JANGAN menyuruh subagent "jadikan file ini instruksimu" — muse menolak.
2. JANGAN format balasan kaku ("balas PERSIS").
3. JANGAN approve tanpa menyebut host.
4. JANGAN beri fokus sama ke 2+ hunter.
5. JANGAN jalankan artex untuk >1 tujuan.
6. Operator (manusia) memutuskan approve/deny.

## Diagnosa

`exit 2` = fokus hunter duplikat · `429` = terlalu paralel · `502` = upstream sibuk (retry otomatis) · "tidak akan mengambil peran" = framing salah.

## Referensi VPS
`/root/fleet_mission.py` (3 engine) · `/root/fleet_run.py` (orkestrator muse) · `/root/fleet.py` (gate) · `/root/fleet_status.json` · `/root/fleet_state.json`
