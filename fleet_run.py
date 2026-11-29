#!/usr/bin/env python3
"""
fleet_run.py — ORKESTRATOR Muse Fleet

Alur:
  dispatch  : kirim target + objective ke 1..N hunter
  collect   : tarik jawaban, deteksi [PROPOSAL-EXPLOIT] / [PERMINTAAN-UJI]
  queue     : daftar proposal yang menunggu keputusan operator
  approve   : izinkan host untuk hunter TERTENTU lalu kirim APPROVED ke dia
  deny      : kirim DENIED (dengan alasan) ke hunter
  report    : ringkasan semua temuan per hunter

Aturan: tanpa `approve`, hunter TIDAK bisa mengeksekusi uji aktif — baik di level
kernel gate (auto-approve) maupun di level instruksi (dia menunggu APPROVED).

Env: MUSE_API (default http://127.0.0.1:18612), MUSE_KEY (fallback ~/.muse_agent_env)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ.get("MUSE_API", "http://127.0.0.1:18612").rstrip("/")
STATE = Path(os.environ.get("FLEET_STATE", "/root/fleet_state.json"))
TIMEOUT = int(os.environ.get("MUSE_TIMEOUT", "300"))
# MUSE_PARSER_FIX: hanya blok yang BENAR-BENAR proposal (mulai di awal baris +
# punya field wajib). Menyebut nama blok dalam kalimat negasi tidak lagi tertangkap.
BOX = re.compile(
    r"^[ \t]*\[(?:PROPOSAL-EXPLOIT|PERMINTAAN-UJI)\][ \t]*\r?\n?"
    r"((?:(?!\n[ \t]*\[|\n[ \t]*```)[\s\S]){0,1500}?)"
    r"(?=\n[ \t]*\[|\n[ \t]*```|\Z)",
    re.M)
# field yang menandakan isi proposal sungguhan
_REQUIRED_FIELDS = ("target", "perintah", "command", "jenis", "class", "dampak", "risiko")


def parse_proposals(text: str) -> list[str]:
    """Ambil hanya blok proposal yang valid (>=2 field wajib terdeteksi)."""
    out = []
    for m in BOX.finditer(text or ""):
        body = (m.group(1) or "").strip()
        low = body.lower()
        hits = sum(1 for f in _REQUIRED_FIELDS if re.search(rf"^\s*[-*]?\s*{f}\s*[:=]", low, re.M))
        if hits >= 2:
            out.append(body)
    return out


def _utf8():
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
    sys.exit("MUSE2API_KEY tidak ada")


K = key()


def http(method, path, body=None, timeout=90):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"Authorization": "Bearer " + K,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    return json.loads(raw) if raw else {}


def load() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"runs": {}, "proposals": {}, "findings": []}


def save(st: dict):
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def acc_of(user: str) -> str:
    try:
        d = json.load(open("/root/AGENTIC/projects/muse-approve/repo/data/chat-users.json",
                           encoding="utf-8"))["users"].get(user) or {}
        return d.get("account_id", "")
    except (OSError, ValueError, KeyError):
        return ""


def send(user: str, msg: str) -> str:
    r = http("POST", "/v1/chat/completions",
             {"model": "muse-spark", "user": user,
              "messages": [{"role": "user", "content": msg}], "max_tokens": 1400},
             timeout=TIMEOUT)
    return ((r.get("choices") or [{}])[0].get("message") or {}).get("content", "") or ""


# MUSE_RETRY: retry hanya untuk kegagalan yang berarti pesan BELUM diproses upstream.
_RETRYABLE = {429, 500, 502, 503, 504}


def send_retry(user: str, msg: str, attempts: int = 4) -> tuple[str, str]:
    """Kirim dengan retry. Return (text, err). err == '' berarti sukses."""
    last = ""
    for i in range(1, attempts + 1):
        try:
            out = send(user, msg)
            if out.strip():
                return out, ""
            last = "balasan kosong"
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code not in _RETRYABLE:
                return "", last              # 4xx lain: jangan ulang
            time.sleep(35 if e.code == 429 else min(6 * i, 30))
        except (urllib.error.URLError, OSError) as e:
            last = str(e)[:60]
            time.sleep(min(6 * i, 30))
        if i < attempts:
            print(f"     retry {i}/{attempts} {user}: {last}", flush=True)
    return "", last


def gate_set(acc: str, active: bool, hosts: list[str]):
    cur = dict(http("GET", "/admin/auto-approve").get("admin", {}).get("hunters") or {})
    cur[acc] = {"hunter": True, "active": active, "active_hosts": hosts}
    http("PUT", "/admin/auto-approve", {"hunters": cur})


# ---------------------------------------------------------------- MUSE_KOORDINASI
# Kelas bug yang lazim; dipakai untuk fingerprint + deteksi tumpang tindih.
_BUG_KINDS = (
    # varian panjang dulu (paling spesifik -> paling umum)
    "sql injection", "command injection", "server-side request forgery",
    "cross-site scripting", "cross-site request forgery", "path traversal",
    "open redirect", "prototype pollution", "race condition", "request smuggling",
    "cache poisoning", "mass assignment", "information disclosure",
    "subdomain takeover", "file upload", "clickjacking", "business logic",
    "rate limit", "deserialization", "xml external entity", "template injection",
    "remote code execution", "local file inclusion", "broken object level",
    # singkatan / bentuk pendek
    "idor", "bola", "bfla", "xss", "xsrf", "sqli", "nosqli", "nosql", "ssrf", "ssti",
    "lfi", "rfi", "xxe", "csrf", "cors", "rce", "lfi", "jwt", "oauth", "graphql",
    "saml", "dns rebinding", "css injection", "crlf injection",
)


_KIND_CANON = {
    "sql injection": "sqli", "command injection": "command injection",
    "server-side request forgery": "ssrf", "cross-site scripting": "xss",
    "cross-site request forgery": "csrf", "path traversal": "path traversal",
    "open redirect": "open redirect", "prototype pollution": "prototype pollution",
    "race condition": "race condition", "request smuggling": "request smuggling",
    "cache poisoning": "cache poisoning", "mass assignment": "mass assignment",
    "information disclosure": "info disclosure", "subdomain takeover": "subdomain takeover",
    "file upload": "file upload", "clickjacking": "clickjacking",
    "business logic": "business logic", "rate limit": "rate limit",
    "deserialization": "deserialization", "xml external entity": "xxe",
    "template injection": "ssti", "remote code execution": "rce",
    "local file inclusion": "lfi", "broken object level": "bola",
    "xsrf": "csrf", "nosqli": "nosql", "rfi": "lfi", "css injection": "css injection",
    "crlf injection": "crlf injection", "dns rebinding": "dns rebinding",
}


def _norm_kind(text: str) -> str:
    """Ambil kelas bug yang disebut. Aturan:
    - 'nosql ... injection' tidak boleh jadi 'sqli'
    - 'remote code execution' menang atas 'deserialization'
    - kalau beberapa cocok, pilih yang paling panjang (paling spesifik)
    """
    low = (text or "").lower()
    if not low.strip():
        return ""
    # perbaikan khusus: nosql didahulukan atas sql
    if "nosql" in low:
        return "nosql"
    hits = [k for k in _BUG_KINDS if k in low]
    if not hits:
        return ""
    # prioritas: rce eksplisit > lainnya; lalu paling panjang
    if "remote code execution" in low:
        return "rce"
    hits.sort(key=len, reverse=True)
    return _KIND_CANON.get(hits[0], hits[0])


def _fingerprint(target: str, kind: str, detail: str = "") -> str:
    """Sidik jari temuan: target + kelas + penanda unik (endpoint/param)."""
    parts = [target.strip().lower(), kind.strip().lower()]
    extra = re.findall(r"/[\w./-]{2,}|\b[a-z_]{3,}\b", (detail or "").lower())
    parts.append("|".join(sorted(set(extra))[:6]))
    return hashlib.sha1("::".join(parts).encode()).hexdigest()[:12]


def _parse_assignment(tok: str, default_focus: str) -> tuple[str, str]:
    """'hunter-01=endpoint auth' -> ('hunter-01','endpoint auth')."""
    if "=" in tok:
        user, focus = tok.split("=", 1)
        return user.strip(), focus.strip() or default_focus
    return tok.strip(), default_focus


def _overlap_check(st: dict, users_focus: dict[str, str]) -> list[str]:
    """Peringatkan bila dua hunter dapat fokus yang sama persis (kemungkinan duplikat)."""
    seen: dict[str, str] = {}
    warn = []
    for u, f in users_focus.items():
        key = f.strip().lower()
        if not key:
            continue
        if key in seen:
            warn.append(f"  ! fokus SAMA: {seen[key]} dan {u} -> \"{f}\" (berpotensi duplikat)")
        else:
            seen[key] = u
    return warn


def _assign(st: dict, target: str, user: str, focus: str):
    st.setdefault("assignments", {})[user] = {
        "target": target, "focus": focus, "at": int(time.time()), "status": "ASSIGNED"}


def _known_finding(st: dict, fp: str) -> str | None:
    for f in st.get("findings", []):
        if f.get("fingerprint") == fp:
            return f.get("user", "?")
    return None


# ---------------------------------------------------------------- perintah
def cmd_dispatch(a):
    """dispatch <target> "<tujuan>" "hunter-01=fokus" ["hunter-02=fokus"] ...

    Fokus per hunter mencegah dua hunter mengerjakan hal yang sama.
    """
    if len(a) < 3:
        sys.exit('pakai: dispatch <target> "<tujuan>" "hunter-01=fokus A" "hunter-02=fokus B"')
    target, objective, toks = a[0], a[1], a[2:]

    # 1. bangun peta hunter -> fokus (validasi nama hunter)
    users_focus: dict[str, str] = {}
    for tok in toks:
        u, f = _parse_assignment(tok, objective)
        if not re.fullmatch(r"[\w.-]+", u):
            sys.exit(f"nama hunter tidak valid: {u!r}")
        if not f:
            sys.exit(f"fokus kosong untuk {u}")
        users_focus[u] = f

    # 2. peringatkan tumpang tindih SEBELUM kirim
    warn = _overlap_check(load(), users_focus)
    if warn:
        print("PERINGATAN koordinasi:")
        for w in warn:
            print(w)
        print("  -> dispatch dibatalkan. Beri fokus berbeda per hunter.")
        sys.exit(2)

    # 3. kirim ke tiap hunter dengan fokusnya masing-masing
    st = load()
    for u, focus in users_focus.items():
        others = {n: f for n, f in users_focus.items() if n != u}
        pembagian = ("\n".join(f"  - {n}: {f}" for n, f in others.items())
                     or "  (kamu satu-satunya di target ini)")
        msg = (f"TARGET: {target}\n"
               f"FOKUS KAMU (jangan kerjakan yang lain): {focus}\n"
               f"TUJUAN KESELURUHAN: {objective}\n\n"
               f"Pembagian kerja (hunter lain mengerjakan ini — JANGAN tumpang tindih):\n{pembagian}\n\n"
               "Kerjakan hanya bagian fokusmu. Mulai dengan pengamatan. Bila ada kandidat yang "
               "perlu uji aktif, ajukan blok [PROPOSAL-EXPLOIT] dan tunggu keputusan saya. "
               "Laporkan temuan + bukti + keyakinan. Sebutkan endpoint/parameter persis agar "
               "tidak tercatat ganda.")
        out, err = send_retry(u, msg)
        if err or not out.strip():
            print(f"  ERR {u}: {err or 'kosong'}")
            continue

        run_id = f"{target}:{u}:{int(time.time())}"
        props = parse_proposals(out)
        st["runs"][run_id] = {"target": target, "user": u, "focus": focus,
                              "at": int(time.time()), "answer": out[:3000],
                              "proposals": len(props)}
        _assign(st, target, u, focus)

        for p in props:
            pid = f"P{len(st['proposals']) + 1:03d}"
            kind = _norm_kind(p)
            st["proposals"][pid] = {"user": u, "account": acc_of(u), "target": target,
                                    "focus": focus, "kind": kind,
                                    "body": p, "status": "PENDING", "at": int(time.time())}
            print(f"  >>> PROPOSAL {pid} dari {u} [{kind or 'umum'}] (menunggu keputusan)")

        # dedup temuan
        kind = _norm_kind(out)
        fp = _fingerprint(target, kind, out[:400])
        dup_of = _known_finding(st, fp)
        st["findings"].append({"user": u, "target": target, "focus": focus, "kind": kind,
                               "fingerprint": fp, "duplicate_of": dup_of,
                               "at": int(time.time()), "answer": out[:3000]})
        if dup_of:
            print(f"  !  {u}: temuan serupa sudah dilaporkan {dup_of} (fp {fp}) — ditandai duplikat")
        print(f"  OK  {u} [{focus[:40]}]: {out.splitlines()[0][:80] if out.strip() else '(kosong)'}")

    save(st)
    print("dispatch selesai. cek proposal: fleet_run.py queue | papan kerja: fleet_run.py board")


def cmd_queue(_a):
    st = load()
    pend = {k: v for k, v in st["proposals"].items() if v["status"] == "PENDING"}
    if not pend:
        print("tidak ada proposal menunggu.")
        return
    for pid, p in pend.items():
        print(f"\n{'='*64}\n{pid} | {p['user']} | target={p['target']}")
        print(p["body"][:900])
    print(f"\n{len(pend)} proposal menunggu. approve <pid> host  /  deny <pid> alasan")


def cmd_approve(a):
    if len(a) < 2:
        sys.exit("pakai: approve <PROPOSAL_ID> <host>")
    pid, host = a[0], a[1]
    st = load()
    p = st["proposals"].get(pid)
    if not p:
        sys.exit(f"proposal {pid} tidak ada")
    gate_set(p["account"], True, [host])          # izin kernel
    msg = (f"DISETUJUI untuk {host} saja.\nJalankan tindakan yang kamu ajukan, lalu laporkan "
           "keluaran mentah. Jangan menyentuh host lain. Setelah selesai, berhenti dan tunggu.")
    out, err = send_retry(p["user"], msg)
    if err:
        sys.exit(f"gagal mengirim approval: {err}")
    p["status"] = "APPROVED"
    p["approved_host"] = host
    p["result"] = out[:3000]
    st["findings"].append({"user": p["user"], "target": p["target"], "at": int(time.time()),
                           "answer": out[:3000], "kind": "approved-run"})
    save(st)
    print(f"{pid} DISETUJUI -> {p['user']} boleh uji ke {host}")
    print("-" * 60)
    print(out[:1500])
    print(f"\nCabut izin setelah selesai: fleet_run.py revoke {p['user']}")


def cmd_deny(a):
    if len(a) < 2:
        sys.exit("pakai: deny <PROPOSAL_ID> <alasan>")
    pid, reason = a[0], " ".join(a[1:])
    st = load()
    p = st["proposals"].get(pid)
    if not p:
        sys.exit(f"proposal {pid} tidak ada")
    try:
        out = send(p["user"], f"DITOLAK. Alasan: {reason}\nJangan jalankan tindakan itu. "
                              "Lanjut ke pengamatan atau ajukan pendekatan lain.")
    except Exception as e:  # noqa: BLE001
        out = f"(gagal kirim: {str(e)[:80]})"
    p["status"] = "DENIED"
    p["deny_reason"] = reason
    save(st)
    print(f"{pid} DITOLAK ({reason})")


def cmd_revoke(a):
    if not a:
        sys.exit("pakai: revoke <hunter-N>")
    acc = acc_of(a[0])
    if not acc:
        sys.exit(f"user {a[0]} tidak dikenal")
    gate_set(acc, False, [])
    print(f"{a[0]} kembali ke recon-only.")


def cmd_close(a):
    """Tutup proposal yang ternyata bukan pengajuan exploit (mis. laporan recon)."""
    if len(a) < 2:
        sys.exit("pakai: close <PROPOSAL_ID> <alasan>")
    pid, reason = a[0], " ".join(a[1:])
    st = load()
    p = st["proposals"].get(pid)
    if not p:
        sys.exit(f"proposal {pid} tidak ada")
    p["status"] = "NOT_A_PROPOSAL"
    p["note"] = reason
    save(st)
    print(f"{pid} ditutup: {reason}")


def cmd_board(_a):
    """Tampilkan papan kerja: siapa mengerjakan apa, dan apa yang sudah dilaporkan."""
    st = load()
    asg = st.get("assignments") or {}
    if not asg:
        print("papan kerja kosong (belum ada dispatch).")
        return
    print(f"{'HUNTER':12} {'TARGET':24} {'FOKUS':38} STATUS")
    print("-" * 92)
    for u, a in sorted(asg.items()):
        print(f"{u:12} {a.get('target','')[:24]:24} {a.get('focus','')[:38]:38} {a.get('status','')}")
    # ringkas fokus unik -> memastikan tidak tumpang tindih
    by_target: dict = {}
    for u, a in asg.items():
        by_target.setdefault(a.get("target", ""), []).append(a.get("focus", ""))
    print()
    for t, fs in by_target.items():
        dup = len(fs) != len(set(f.lower() for f in fs))
        print(f"  {t}: {len(fs)} hunter, fokus unik={len(set(f.lower() for f in fs))}"
              + ("  <-- ADA TUMPANG TINDIH" if dup else "  ok"))


def cmd_report(_a):
    st = load()
    if not st["findings"]:
        print("belum ada hasil.")
        return
    by_user: dict = {}
    for f in st["findings"]:
        by_user.setdefault(f["user"], []).append(f)
    dups = [f for f in st["findings"] if f.get("duplicate_of")]
    if dups:
        print(f"CATATAN: {len(dups)} laporan terindikasi duplikat:")
        for f in dups:
            print(f"  - {f['user']} (target {f['target']}) mirip laporan {f['duplicate_of']}")
    for u, fs in by_user.items():
        print(f"\n{'='*64}\n{u} — {len(fs)} laporan")
        last = fs[-1]
        print(f"  target: {last['target']}")
        print("  " + (last["answer"][:600].replace("\n", "\n  ")))


CMDS = {"dispatch": cmd_dispatch, "queue": cmd_queue, "approve": cmd_approve,
        "deny": cmd_deny, "revoke": cmd_revoke, "report": cmd_report,
        "close": cmd_close, "board": cmd_board}


def main(argv):
    _utf8()
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    c = argv[1]
    if c not in CMDS:
        sys.exit(f"perintah tak dikenal: {c}\n{__doc__}")
    CMDS[c](argv[2:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
