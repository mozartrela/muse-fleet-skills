# Fleet Gate — 2-Mode (recon bebas / exploit setelah APPROVED)

Gate ini **di level service muse (VPS)**, bukan di satu profil bot. Artinya berlaku sama
untuk bot2, bot default, maupun saat kamu jalankan dari lokal (lewat SSH tunnel).

## Konsep

| Mode | Yang boleh jalan otomatis | Kapan |
|---|---|---|
| **recon** (default) | baca file, `grep`/`rg`, `git clone`, `curl GET` ke domain aman, browser | selalu, tanpa izin |
| **aktif** | scanner (`nmap`/`nuclei`/`ffuf`/`gobuster`/…) + `curl` POST/`-d` — **hanya ke host yang di-approve** | setelah operator bilang APPROVED |

Akun non-hunter **tidak tersentuh** (perilaku lama tetap jalan). Yang dikunci hanya akun
yang didaftarkan sebagai `hunter`.

## Protokol (wajib, lihat HUNTER.md)

1. Subagent menemukan kandidat → kirim `[PROPOSAL-EXPLOIT]`
   (target, class, perintah eksak, kenapa, dampak, risiko, confidence).
2. Orchestrator menjelaskan ke operator.
3. Operator **APPROVED** → operator (atau orchestrator atas perintahnya) mengizinkan host:
   ```
   python3 fleet.py approve <account_id> <host>
   ```
4. Subagent menjalankan perintah → lapor hasil.
5. Selesai → cabut izin:
   ```
   python3 fleet.py revoke <account_id>
   ```

## Perintah

```bash
python3 fleet.py status                     # ringkas semua akun + hunter + mode
python3 fleet.py hunters                    # daftar hunter saja
python3 fleet.py hunter <acc> on|off        # tandai / lepas sebagai hunter
python3 fleet.py approve <acc> host [host…] # MODE AKTIF ke host tertentu
python3 fleet.py revoke <acc>               # kembali recon-only
python3 fleet.py bind <user> <acc> [persona.txt]
python3 fleet.py unbind <user>
python3 fleet.py ask <user> "pertanyaan"    # kirim pesan ke subagent
```

Dari **lokal** (bukan di VPS):

```bash
ssh -L 18612:127.0.0.1:18612 root@<vps> -N &
export MUSE_API=http://127.0.0.1:18612
export MUSE_KEY=<MUSE2API_KEY dari /root/.muse_agent_env>
python3 fleet.py status
```

## Guardrail yang tetap tegak (walaupun aktif)

- Host di luar `active_hosts` → **tidak** dieksekusi (pending, subagent harus minta lagi).
- `active=true` tanpa `active_hosts` → semua aksi aktif **tetap pending** (fail-safe).
- Kredensial (`-H Authorization`, `-u user:pass`, cookie) → diblok blacklist.
- Kirim password/cookie/secret, baca `.env`/`.ssh`, pembayaran → **selalu diblok**.
- `rm -rf`, `sudo`, `chmod` → diblok.

## Catatan operasional

- Gate butuh `MUSE2API_HUNTER_ACCOUNTS` (opsional) atau pendaftaran via admin API.
- Perubahan kode gate ada di `approval_rules.py` + `approval.py` (penanda `MUSE_HUNTER_GATE`).
- Setelah ubah kode: `systemctl restart muse-agent`.

## Fleet init (bind akun jadi hunter)

```bash
# di VPS — bind semua akun yang belum terpakai jadi hunter-02..N, prime, daftarkan gate (mode recon)
/root/venv_xl/bin/python /root/fleet_init.py
```

Idempoten: hunter yang sudah primed dilewati. Tahan 502 upstream (retry backoff),
akun yang gagal dilaporkan di akhir dan tidak menghentikan sisanya.

