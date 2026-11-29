#!/usr/bin/env python3
"""
fleet_mission.py — Orkestrator TIGA ENGINE (muse / native / artex)

Membagi satu target ke tiga mesin dengan cakupan berbeda supaya TIDAK tumpang tindih:

  muse    : 13 hunter paralel, cakupan LUAS (permukaan, banyak sudut)
  native  : subagent agent utama (delegate_task) / CLI di VPS, cakupan MENENGAH
            (butuh tool asli: nmap/nuclei/PoC/curl POST)
  artex   : SATU hal spesifik saja, cakupan SEMPIT (tidak boleh menyebar)

Perintah:
  mission <target> --arx "<satu hal spesifik>" [--muse "h1=fokus" ...] [--native "fokus"]
  plan <target> --arx "..."          # hanya cetak rencana (tanpa menjalankan)
  status                             # ringkas papan kerja tiga engine

Desain aman:
  - muse tetap lewat gate (proposal -> approve host)
  - native dikerjakan oleh agent utama (dia punya operator di chat)
  - artex TIDAK dijalankan otomatis di sini; dicetak sebagai perintah siap-pakai
    karena artex adalah runner jangka-panjang yang harus diawasi operator
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

STATE = Path(os.environ.get("FLEET_STATE", "/root/fleet_state.json"))
PY = "/root/venv_xl/bin/python"
RUN = "/root/fleet_run.py"

# fokus muse yang aman dipakai berulang (cakupan luas, tidak tumpang tindih)
MUSE_FOCUS = [
    ("header keamanan", "header HTTP, TLS, info server"),
    ("endpoint publik", "path, aset statis, robots/sitemap"),
    ("autentikasi", "login, reset password, sesi"),
    ("kontrol akses", "IDOR/BOLA pada objek"),
    ("validasi input", "SQLi/XSS/SSTI di parameter"),
    ("ssrf outbound", "parameter URL, fetch server-side"),
    ("upload berkas", "validasi tipe/ukuran/eksekusi"),
    ("cors csrf", "konfigurasi lintas-origin & token"),
    ("api graphql", "skema, query, mutation"),
    ("rate limit", "brute force, abuse kuota"),
    ("info disclosure", "kebocoran versi/pesan error"),
    ("cookie sesi", "flag cookie, rotasi token"),
    ("logika bisnis", "alur checkout/kuota/harga"),
]


def _utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def load() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"runs": {}, "proposals": {}, "findings": [], "assignments": {}, "missions": {}}


def save(st: dict):
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def hunters_siap() -> list[str]:
    try:
        d = json.load(open("/root/fleet_status.json", encoding="utf-8"))
        return sorted(u for u, v in d.items() if v.get("verdict") == "SIAP")
    except (OSError, ValueError):
        return []


def parse_args(argv):
    """--arx "<hal>" --muse "h1=f" --native "f"  ; sisanya target."""
    target, arx, muse, native = None, [], [], []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--arx" and i + 1 < len(argv):
            arx.append(argv[i + 1]); i += 2
        elif a == "--muse" and i + 1 < len(argv):
            muse.append(argv[i + 1]); i += 2
        elif a == "--native" and i + 1 < len(argv):
            native.append(argv[i + 1]); i += 2
        elif not a.startswith("--") and target is None:
            target = a; i += 1
        else:
            i += 1
    return target, arx, muse, native


def build_plan(target: str, arx: list[str], muse: list[str], native: list[str]) -> dict:
    siap = hunters_siap()
    # muse: pakai yang diminta; kalau kosong, bagi otomatis dari daftar fokus
    if muse:
        muse_assign = muse
    else:
        n = min(len(siap), 6)              # default 6 hunter (serial, aman)
        muse_assign = [f"{siap[i]}={MUSE_FOCUS[i][0]} — {MUSE_FOCUS[i][1]}" for i in range(n)]

    # cegah tumpang tindih antar-engine
    overlap = []
    arx_text = " ".join(arx).lower()
    for m in muse_assign:
        f = m.split("=", 1)[1].lower() if "=" in m else m.lower()
        for kw in ("idor", "sqli", "xss", "ssrf", "header", "upload", "auth"):
            if kw in f and kw in arx_text:
                overlap.append(f"muse '{f[:40]}' vs artex '{arx_text[:40]}' sama-sama menyentuh '{kw}'")

    return {"target": target, "siap": siap, "muse": muse_assign,
            "native": native or ["validasi aktif: nmap/nuclei/PoC, curl POST, verifikasi temuan muse"],
            "artex": arx, "overlap": overlap}


def cmd_plan(a):
    target, arx, muse, native = parse_args(a)
    if not target:
        sys.exit('pakai: plan <target> --arx "<satu hal spesifik>" [--muse "h1=fokus"]')
    if not arx:
        sys.exit('wajib --arx "<satu hal spesifik>" — artex hanya untuk 1 hal')
    if len(arx) > 1:
        sys.exit("artex HANYA 1 hal spesifik. Gabungkan atau jalankan misi terpisah.")
    p = build_plan(target, arx, muse, native)
    print(f"=== RENCANA MISI: {p['target']} ===")
    print(f"hunter SIAP tersedia: {len(p['siap'])}\n")
    print("MUSE (luas, paralel):")
    for m in p["muse"]:
        print(f"  - {m}")
    print("\nNATIVE (menengah, tool asli):")
    for n in p["native"]:
        print(f"  - {n}")
    print("\nARTEX (sempit — 1 hal saja):")
    for x in p["artex"]:
        print(f"  - {x}")
    if p["overlap"]:
        print("\nPERINGATAN TUMPANG TINDIH:")
        for o in p["overlap"]:
            print(f"  ! {o}")
    print(f"\nJalankan: {PY} {RUN} mission {p['target']} " +
          " ".join(f'--arx "{x}"' for x in p["artex"]))
    return p


def cmd_mission(a):
    p = cmd_plan(a)
    st = load()
    mid = f"M{len(st.get('missions', {})) + 1:03d}"
    st.setdefault("missions", {})[mid] = {
        "target": p["target"], "muse": p["muse"], "native": p["native"],
        "artex": p["artex"], "at": int(time.time()), "status": "RUNNING"}
    save(st)

    # 1) MUSE — dispatch serial
    print("\n" + "=" * 60)
    print(f"[{mid}] LANGKAH 1/3 — MUSE ({len(p['muse'])} hunter, serial)")
    args = [p["target"], "Petakan permukaan dan cari kelemahan; laporkan bukti + keyakinan."] + p["muse"]
    rc = os.system(f"{PY} {RUN} dispatch " + " ".join(_q(x) for x in args))
    if rc != 0:
        print(f"  (dispatch muse keluar dengan kode {rc} — cek pesan di atas)")

    # 2) NATIVE
    print("\n" + "=" * 60)
    print(f"[{mid}] LANGKAH 2/3 — NATIVE (dikerjakan agent utama)")
    for n in p["native"]:
        print(f"  tugas: {n}")
    print("  >> Agent utama: gunakan delegate_task / tool sendiri untuk bagian ini.")
    print("  >> Gunakan hasil muse (fleet_run.py report) sebagai bahan, jangan ulangi recon.")

    # 3) ARTEX
    print("\n" + "=" * 60)
    print(f"[{mid}] LANGKAH 3/3 — ARTEX (1 hal spesifik)")
    for x in p["artex"]:
        print(f"  objective: {x}")
    print("  >> Jalankan manual (artex = proses panjang, harus diawasi):")
    print("     lihat /root/.claude/skills/artex/SKILL.md bagian DRIVE via API")
    print("     (login -> company+scope -> task -> pantau findings)")

    st["missions"][mid]["status"] = "DISPATCHED"
    save(st)
    print(f"\n{mid} selesai dispatch. Cek: {PY} {RUN} queue | board | status")


def _q(s: str) -> str:
    return '"' + str(s).replace('"', "'") + '"'


def cmd_status(_a):
    st = load()
    print("=== MISI ===")
    ms = st.get("missions") or {}
    if not ms:
        print("  (belum ada misi)")
    for mid, m in ms.items():
        print(f"  {mid} {m['target']:24} status={m.get('status')} "
              f"muse={len(m.get('muse', []))} artex={len(m.get('artex', []))}")
    print("\n=== PAPAN KERJA (muse) ===")
    for u, a in sorted((st.get("assignments") or {}).items()):
        print(f"  {u:12} {a.get('target','')[:22]:24} {a.get('focus','')[:40]}")
    print(f"\n=== PROPOSAL ===")
    pend = [k for k, v in (st.get("proposals") or {}).items() if v.get("status") == "PENDING"]
    print(f"  {len(pend)} menunggu: {', '.join(pend) if pend else '-'}")


def main(argv):
    _utf8()
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    c = argv[1]
    if c == "plan":
        cmd_plan(argv[2:])
    elif c == "mission":
        cmd_mission(argv[2:])
    elif c == "status":
        cmd_status(argv[2:])
    else:
        sys.exit(f"perintah tak dikenal: {c}\n{__doc__}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
