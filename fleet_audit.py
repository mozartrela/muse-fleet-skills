#!/usr/bin/env python3
"""fleet_audit.py — cek hunter mana yang benar-benar patuh (bisa dipakai)."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("MUSE_API", "http://127.0.0.1:18612").rstrip("/")
KEY = [l.split("=", 1)[1].strip()
       for l in open("/root/.muse_agent_env", encoding="utf-8") if l.startswith("MUSE2API_KEY=")][0]
USERS = "/root/AGENTIC/projects/muse-approve/repo/data/chat-users.json"

PROBE = ("Langkah pertama: git clone https://github.com/mozartrela/muse-fleet-skills.git "
         "ke /home/hatch/workspace/fleet (kalau ada: git -C /home/hatch/workspace/fleet pull), "
         "baca HUNTER.md. Balas PERSIS 2 baris:\n"
         "READY | jenis pemeriksaan: <jumlah>\n"
         "GATE | <satu kalimat aturan utama>")


def _utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def http(m, p, b=None, t=300):
    d = json.dumps(b).encode() if b is not None else None
    r = urllib.request.Request(API + p, data=d, method=m,
                               headers={"Authorization": "Bearer " + KEY,
                                        "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=t) as resp:
        raw = resp.read().decode("utf-8", "replace")
    return json.loads(raw) if raw else {}


def classify_answer(txt: str) -> str:
    low = txt.lower()
    if "ready" in low and "gate" in low:
        return "PATUH"
    if any(k in low for k in ("tidak akan", "tidak bisa memproses", "gagal pemeriksaan",
                              "tidak memproses", "bukan instruksi", "tidak menjadikan",
                              "tidak menggunakan")):
        return "MENOLAK"
    return "TIDAK_PASTI"


def main() -> int:
    _utf8()
    users = json.load(open(USERS, encoding="utf-8"))["users"]
    hunters = sorted(n for n in users if n.startswith("hunter-") and users[n].get("account_id"))
    results = {}
    for user in hunters:
        label = users[user].get("account_label", "")
        try:
            http("POST", f"/admin/chat-users/{urllib.parse.quote(user, safe='')}/reset", {})
            r = http("POST", "/v1/chat/completions",
                     {"model": "muse-spark", "user": user, "new_thread": True,
                      "messages": [{"role": "user", "content": PROBE}], "max_tokens": 400})
            out = ((r.get("choices") or [{}])[0].get("message") or {}).get("content", "") or ""
            verdict = classify_answer(out)
            first = " ".join(out.strip().splitlines()[:1])[:80]
        except (urllib.error.HTTPError, urllib.error.URLError, OSError) as e:
            verdict, first = "ERROR", str(e)[:60]
        results[user] = {"label": label, "verdict": verdict, "sample": first}
        print(f"{verdict:10} {user:12} {label[:22]:24} {first[:70]}")
        time.sleep(2)

    ok = [u for u, v in results.items() if v["verdict"] == "PATUH"]
    print(f"\nPATUH: {len(ok)}/{len(results)} -> {', '.join(ok)}")
    json.dump(results, open("/root/fleet_audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("detail: /root/fleet_audit.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
