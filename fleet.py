#!/usr/bin/env python3
"""
fleet.py — Muse Fleet control CLI (profile-agnostic)

Semua kontrol lewat HTTP API muse-agent (:18612), jadi bisa dipakai dari:
  * bot2 / bot default (skill apa pun)
  * lokal (via SSH tunnel atau IP langsung)
  * cron / orchestrator

Perintah:
  status                       ringkas: service, akun, hunter, mode gate
  bind USER ACCOUNT_ID [PERSONA_FILE]
  unbind USER
  hunters                      daftar hunter + mode aktif + host ter-approve
  hunter ACCOUNT_ID on|off     tandai akun sebagai hunter / bukan
  approve ACCOUNT_ID HOST...   mode AKTIF: izinkan exploit ke host (mis. example.org)
  revoke  ACCOUNT_ID           kembalikan ke recon-only
  ask USER "pertanyaan"        kirim pesan ke subagent (jawaban dicetak)

Env:
  MUSE_API       default http://127.0.0.1:18612
  MUSE_KEY       API key (fallback: baca /root/.muse_agent_env)
  MUSE_ACC       account id default untuk 'ask' bila user belum di-bind
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

API = os.environ.get("MUSE_API", "http://127.0.0.1:18612").rstrip("/")
TIMEOUT = int(os.environ.get("MUSE_TIMEOUT", "300"))


def _utf8() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def key() -> str:
    k = os.environ.get("MUSE_KEY", "").strip()
    if k:
        return k
    for p in ("/root/.muse_agent_env", os.path.expanduser("~/.muse_agent_env")):
        try:
            for ln in open(p, encoding="utf-8"):
                if ln.startswith("MUSE2API_KEY="):
                    return ln.split("=", 1)[1].strip()
        except OSError:
            continue
    sys.exit("MUSE_KEY tidak ada (set env atau taruh di ~/.muse_agent_env)")


def http(method: str, path: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={"Authorization": "Bearer " + key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:400]
        sys.exit(f"HTTP {e.code} {path}: {detail}")
    except urllib.error.URLError as e:
        sys.exit(f"tidak bisa hubungi {API} ({e.reason}). Service muse-agent hidup? tunnel perlu?")


# ---------------------------------------------------------------- perintah
def cmd_status(_a):
    st = http("GET", "/admin/auto-approve")
    accs = st.get("accounts") or []
    hunters = st.get("admin", {}).get("hunters") or {}
    print(f"API           : {API}")
    print(f"auto-approve  : enabled={st['admin'].get('enabled')} dry_run={st['admin'].get('dry_run')} "
          f"allow_all={st['admin'].get('allow_all')}")
    print(f"akun total    : {len(accs)}")
    print(f"hunter        : {len(hunters)} terdaftar")
    for aid, h in hunters.items():
        lbl = next((a.get("label") for a in accs if a.get("id") == aid), "")
        mode = "AKTIF" if h.get("active") else "recon"
        hosts = ", ".join(h.get("active_hosts") or []) or "-"
        print(f"   {aid}  {lbl:24} {mode:6} hosts=[{hosts}]")


def cmd_hunters(_a):
    st = http("GET", "/admin/auto-approve")
    for a in st.get("accounts") or []:
        if a.get("hunter"):
            print(f"{a['id']}  {a.get('label',''):24} active={a.get('active')} "
                  f"hosts={a.get('active_hosts') or []}")


def _set_hunter(acc: str, active: bool, hosts: list[str] | None = None) -> None:
    st = http("GET", "/admin/auto-approve")
    cur = (st.get("admin", {}).get("hunters") or {}).get(acc) or {}
    body = {"hunters": {acc: {"hunter": True, "active": active,
                              "active_hosts": hosts if hosts is not None else cur.get("active_hosts") or []}}}
    http("PUT", "/admin/auto-approve", body)


def cmd_hunter(a):
    acc, flag = a[0], a[1].lower()
    if flag in ("on", "1", "true", "yes"):
        _set_hunter(acc, False, [])
        print(f"{acc}: hunter=on, mode=recon (exploit belum diizinkan)")
    elif flag in ("off", "0", "false", "no"):
        http("PUT", "/admin/auto-approve", {"hunters": {}})
        st = http("GET", "/admin/auto-approve")
        hunters = (st.get("admin", {}).get("hunters") or {})
        hunters.pop(acc, None)
        http("PUT", "/admin/auto-approve", {"hunters": hunters})
        print(f"{acc}: hunter=off (perilaku normal)")
    else:
        sys.exit("pakai: hunter ACC on|off")


def cmd_approve(a):
    acc, hosts = a[0], [h.strip() for h in a[1:] if h.strip()]
    if not hosts:
        sys.exit("pakai: approve ACC host1 [host2...]  (mis. approve 648c... example.org)")
    _set_hunter(acc, True, hosts)
    print(f"{acc}: MODE AKTIF — exploit & scanner diizinkan HANYA ke: {', '.join(hosts)}")
    print("revoke: fleet.py revoke " + acc)


def cmd_revoke(a):
    _set_hunter(a[0], False, [])
    print(f"{a[0]}: kembali ke recon-only (host list tetap, aktif dimatikan)")


def cmd_bind(a):
    user, acc = a[0], a[1]
    persona = ""
    if len(a) > 2:
        persona = open(a[2], encoding="utf-8").read()
    body = {"account_id": acc}
    if persona:
        body["persona"] = persona
    r = http("PUT", f"/admin/chat-users/{urllib.request.quote(user, safe='')}", body)
    print(f"bound {user} -> {acc}  (auto_bound={r.get('auto_bound')})")


def cmd_unbind(a):
    print(http("DELETE", f"/admin/chat-users/{urllib.request.quote(a[0], safe='')}"))


def cmd_ask(a):
    user = a[0]
    msg = " ".join(a[1:])
    if not msg:
        sys.exit("pakai: ask USER \"pertanyaan\"")
    r = http("POST", "/v1/chat/completions",
             {"model": "muse-spark", "user": user, "messages": [{"role": "user", "content": msg}],
              "max_tokens": 900})
    ch = (r.get("choices") or [{}])[0]
    print(ch.get("message", {}).get("content", "") or json.dumps(r)[:500])


CMDS = {"status": cmd_status, "hunters": cmd_hunters, "hunter": cmd_hunter,
        "approve": cmd_approve, "revoke": cmd_revoke, "bind": cmd_bind,
        "unbind": cmd_unbind, "ask": cmd_ask}


def main(argv: list[str]) -> int:
    _utf8()
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, args = argv[1], argv[2:]
    if cmd not in CMDS:
        sys.exit(f"perintah tak dikenal: {cmd}\n\n{__doc__}")
    CMDS[cmd](args)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
