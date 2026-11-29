---
skill: agentic-eval
title: "Agentic Eval & Self-Critique"
category: "Meta & Self-Improvement"
load_when: "eval, evaluation, critique, self-critique, review output, critique response, audit jawaban"
pack: SUPERAGENT V10
---

# Agentic Eval & Self-Critique

Ngukur diri sebelum operator yang ngukur. Eval terstruktur, self-critique adversarial, dan **variance testing** (jalanin task N kali → lihat konsistensi). Melengkapi self-audit (audit sistem) & self-improvement (self-improve loop). Tool: `tools/eval.py`. **Read/measure only — gak nyentuh dana, gak edit skill.**

---

## Kenapa ada

self-audit audit struktur, self-improvement belajar dari kegagalan. agentic-eval ngisi celah: **bukti kuantitatif** kalau output bener & stabil. "Kelihatan benar" ≠ "benar konsisten". Eval = jaring sebelum operator ketemu bug.

## 1. Self-critique adversarial (sebelum kirim output berisiko)

Sebelum kirim output yang mahal kalau salah (kode yang gerakin dana, query DB destruktif, strategi), jalankan satu putaran *refute*:

```
1. Tulis output kandidat.
2. Ambil peran SKEPTIK: "gimana ini gagal/salah?" — default ke 'ada yang salah'.
3. Cek tiap klaim: ada bukti? edge case? asumsi tak teruji?
4. Lolos → kirim. Gak lolos → revisi, ulang.
```

Beda dari reflection loop skill-registry (yang cek kualitas/kelengkapan): self-critique agentic-eval **mencari cara output ini salah secara faktual/logis**, bukan cuma rapi.

## 2. Eval terstruktur

```python
from eval import Eval, Case
ev = Eval("mint-detector")
ev.add(Case(input="opensea.io/.../1", expect=lambda r: r["fn"]=="mintPublic"))
ev.add(Case(input="zora.co/collect/...", expect=lambda r: r["price_eth"] > 0))
result = ev.run(target_fn, repeat=1)
print(result.summary())   # pass_rate, failures dengan input + actual vs expect
```

Pola: kumpulkan kasus nyata (terutama yang pernah gagal — tarik dari memory/self-improvement), assert properti, jalankan tiap kali ubah logic. Regression net.

## 3. Variance testing (rare — high value)

LLM/agent non-deterministik. Task yang "kadang jalan" itu jebakan. Ukur:

```python
from eval import variance
v = variance(task_fn, input=payload, runs=10)
print(v.report())
# → consistency: 0.7 (7/10 sama), modes: {"ok":7,"timeout":2,"wrong_fn":1}
#   verdict: FLAKY — jangan auto_confirm task ini sampai >0.95
```

Aturan keputusan:
- consistency ≥ 0.95 → boleh masuk automation/`auto_confirm`.
- 0.7–0.95 → butuh konfirmasi per-run, atau perbaiki prompt/logic.
- < 0.7 → **jangan otomasi**. Cari sumber variance (prompt ambigu? RPC flaky? race?) — masuk systematic-debug.

Variance tinggi di jalur dana = blokir sampai stabil. Ini mencegah automation yang "biasanya bener" nguras saldo di run ke-8.

## 4. Optimization loop (eval-driven)

```
baseline eval → ubah 1 variabel (prompt/model/param) → eval ulang → bandingkan →
keep kalau pass_rate naik & variance turun → ulang. Satu variabel per iterasi.
```
Jangan ubah banyak sekaligus — gak akan tau mana yang ngefek. Hasil yang menang → catat ke memory (self-improvement) jadi lesson; kalau menyentuh skill file → proposal (frozen-paths, operator acc).

## 5. LLM-as-judge (production-grade)

Untuk output yang gak bisa di-assert dengan `==` (kualitas tulisan, kebenaran reasoning, helpfulness) → pakai LLM lain sebagai juri, dengan rubrik eksplisit:

```python
from eval import llm_judge
verdict = llm_judge(
    output=candidate,
    rubric=["faktual & ada bukti?", "jawab pertanyaan sebenarnya?", "ada halusinasi?"],
    scale=5,                    # skor 1-5 per kriteria + alasan
)   # → {scores:{...}, pass: bool, reasons:[...]}  via model_registry cascade
```

Aturan biar juri gak jadi teater:
- **Rubrik konkret**, bukan "bagus/jelek" — kriteria terpisah + skala.
- **Juri ≠ pembuat** — model/role beda dari yang menghasilkan output (hindari bias self-love).
- **Panel buat taruhan tinggi** — N juri, ambil mayoritas (kurangi variance juri itu sendiri).
- **Juri pun di-eval** — cek konsistensi juri pakai `variance()`; juri yang flaky gak dipercaya.
- Gabung dengan self-critique (§1): juri = perspektif luar, self-critique = refute internal.

---

## Output ke operator

```
📊 eval mint-detector: 18/20 pass (90%) | variance 0.85 FLAKY
   fail: zora-1155 (price=0, expect>0), manifold-edition (timeout 2/10)
   → 2 kasus masuk systematic-debug (hypothesis: Zora protocol fee belum di-handle)
```

Eval & variance = bukti. Temuan → systematic-debug (debug) atau self-improvement (proposal). agentic-eval sendiri gak ngubah apa-apa, cuma ngukur & nunjuk.

---

## REGRESSION SUITE — golden-set across releases (v4.2)
`RegressionSuite` di `tools/eval.py`: rekam output yang udah-benar sekali (golden), lalu tiap naik versi bandingin output baru vs golden. Jadi kamu **tau kalau ada kemampuan yang rusak/melemah saat upgrade**, bukan baru ketahuan pas operator nemu bug. Pelengkap variance (flaky) & eval (correctness).

```python
from eval import RegressionSuite
s = RegressionSuite("mint-detector", "golden/mint.json")
s.add("opensea-721", "opensea.io/.../1").add("zora-1155", "zora.co/.../5")
s.record_baseline(detect_fn)        # sekali, pas output udah bener → kunci golden

# ...rilis berikutnya (mis. naik v4.2→v4.3)...
res = s.run(detect_fn)
print(res.summary())                # FAIL kalau ada output yang berubah
# res.regressed → [(name, golden, actual)] | res.errored | res.new_cases
```
- `normalize=` buat strip field volatil (timestamp, id acak) biar perbandingan stabil.
- Output disimpan JSON (serializable) — commit `golden/*.json` ke repo biar baseline ter-version.
- Wiring rilis: jalanin sebelum bump versi → regress/error apa pun = blocker, audit dulu (systematic-debug) sebelum ship.
