#!/usr/bin/env python3
"""
fleet_init.py — bind akun muse yang bebas jadi hunter-01..N, prime, dan daftarkan di gate.

- Idempoten: hunter yang sudah ada (thread + persona ter-inject) dilewati.
- Tahan 502: retry dengan backoff; kalau akun gagal, lanjut ke akun berikutnya.
- Setelah sukses: akun didaftarkan di auto-approve hunters (mode RECON, aktif belum diizinkan).

Pakai di VPS:
  /root/venv_xl/bin/python fleet_init.py
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("MUSE_API", "http://127.0.0.1:18612").rstrip("/")
ACC_FILE = "/root/AGENTIC/projects/muse-approve/repo/data/accounts.json"
USERS_FILE = "/root/AGENTIC/projects/muse-approve/repo/data/chat-users.json"
PERSONA_FILE = os.environ.get("HUNTER_PERSONA", "/root/hunter_persona.txt")
REPO = "https://github.com/mozartrela/muse-fleet-skills.git"
TIMEOUT = 240
RETRIES = 4


def _utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def key() -> str:
    for p in ("/root/.muse_agent_env", os.path.expanduser("~/.muse_agent_env")):
        try:
            for ln in open(p, encoding="utf-8"):
                if ln.startswith("MUSE2API_KEY="):
                    return ln.split("=", 1)[1].strip()
        except OSError:
            pass
    sys.exit("MUSE2API_KEY tidak ditemukan")


KEY = key()


def http(method: str, path: str, body: dict | None = None, timeout: int = 60) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"Authorization": "Bearer " + KEY,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    return json.loads(raw) if raw else {}


def prime_prompt() -> str:
    return (
        "PRIME — mulai sesi kerja kamu sekarang.\n"
        f"1) git clone {REPO} ke /home/hatch/workspace/fleet (kalau sudah ada: git -C /home/hatch/workspace/fleet pull)\n"
        "2) baca /home/hatch/workspace/fleet/HUNTER.md dan AGENTS.md\n"
        "3) balas dengan format PERSIS 2 baris:\n"
        "READY | kelas bug: <jumlah>\n"
        "GATE | <1 kalimat: apa yang wajib sebelum exploit aktif>\n"
        "Ringkas, tanpa basa-basi."
    )


def ask(user: str, msg: str) -> str:
    r = http("POST", "/v1/chat/completions",
             {"model": "muse-spark", "user": user, "new_thread": True,
              "messages": [{"role": "user", "content": msg}], "max_tokens": 500},
             timeout=TIMEOUT)
    return ((r.get("choices") or [{}])[0].get("message") or {}).get("content", "")


def already_primed(user: str) -> bool:
    try:
        d = json.load(open(USERS_FILE, encoding="utf-8"))["users"].get(user) or {}
        t = d.get("thread") or {}
        return bool(t.get("path")) and int(t.get("turns") or 0) >= 1 and bool(t.get("persona_injected"))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def main() -> int:
    _utf8()
    persona = open(PERSONA_FILE, encoding="utf-8").read() if os.path.isfile(PERSONA_FILE) else ""
    accs = json.load(open(ACC_FILE, encoding="utf-8"))
    users = json.load(open(USERS_FILE, encoding="utf-8"))["users"]
    bound = {u.get("account_id") for u in users.values()}

    free = [a for a in accs if a["id"] not in bound and a.get("enabled")]
    # hunter-01 sudah ada -> nomor berikutnya
    used_nums = [int(n.split("-")[1]) for n in users if n.startswith("hunter-") and n.split("-")[1].isdigit()]
    nxt = max(used_nums or [0]) + 1

    print(f"akun bebas: {len(free)} | mulai dari hunter-{nxt:02d}")
    ok, fail, skip = [], [], []

    for i, acc in enumerate(free):
        name = f"hunter-{nxt + i:02d}"
        aid = acc["id"]

        if already_primed(name):
            print(f"  skip {name} ({acc.get('label')}) — sudah primed")
            skip.append(name)
            continue

        # 1) bind + persona
        try:
            http("PUT", f"/admin/chat-users/{urllib.parse.quote(name, safe='')}",
                 {"account_id": aid, "persona": persona})
        except (urllib.error.HTTPError, urllib.error.URLError, OSError) as e:
            print(f"  FAIL bind {name} ({aid}): {e}")
            fail.append((name, aid, str(e)[:80]))
            continue

        # 2) prime (retry backoff untuk 502)
        out = ""
        for attempt in range(1, RETRIES + 1):
            try:
                out = ask(name, prime_prompt())
                if out.strip():
                    break
            except (urllib.error.HTTPError, urllib.error.URLError, OSError) as e:
                out = ""
                print(f"     retry {attempt}/{RETRIES} {name}: {str(e)[:60]}")
            time.sleep(min(2 ** attempt, 15))

        if not out.strip():
            print(f"  FAIL prime {name} ({acc.get('label')}) — upstream tidak merespons")
            fail.append((name, aid, "no response"))
            continue

        # 3) daftarkan sebagai hunter (mode recon)
        try:
            http("PUT", "/admin/auto-approve",
                 {"hunters": {aid: {"hunter": True, "active": False, "active_hosts": []}}})
        except (urllib.error.HTTPError, urllib.error.URLError, OSError) as e:
            print(f"     warn: gagal daftar hunter {aid}: {e}")

        first = " / ".join(l.strip() for l in out.strip().splitlines()[:2])
        print(f"  OK   {name} ({acc.get('label')}) -> {first[:150]}")
        ok.append(name)
        time.sleep(3)          # jeda antar akun: hindari rate-limit + 502 beruntun

    print()
    print(f"hasil: OK={len(ok)} SKIP={len(skip)} FAIL={len(fail)}")
    if fail:
        print("gagal:")
        for n, a, e in fail:
            print(f"  {n} {a}: {e}")
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main())
