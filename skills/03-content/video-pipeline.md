---
skill: video-pipeline
title: "Video Script-to-Screen Pipeline"
category: "Content & Marketing"
load_when: "bikin video, script video, storyboard, voiceover, subtitle, tiktok video, reels, naskah video"
pack: SUPERAGENT V10
---

# Video Script-to-Screen Pipeline

## DOCTRINE — video pendek = mesin growth terbesar
Topik crypto → paket video utuh dalam sekali jalan: script ber-timing (hook 15% / body / CTA 15%), storyboard shot-by-shot, baris voiceover ID (siap TTS), subtitle SRT. Operator tinggal render & post.

Murni penyusun (offline, deterministik). Render aktual didelegasi ke skill `remotion_video`; TTS ke `voice.py`/general_tools.

## TOOL (v4.2, net-new)
- `tools/video_pipeline.py` — `VideoBrief(topic, key_points, platform, duration_sec, cta)` → `build_segments()` (timeline kontigu hook→points→cta), `to_srt()` (subtitle valid), `build_package()` (script + storyboard + voiceover_lines + srt + meta).

## ALUR STANDAR
```python
from video_pipeline import VideoBrief, build_package
brief = VideoBrief(topic="3 Airdrop Base Worth Difarming",
    key_points=["ZkProtoX points", "BaseSwap volume", "Aerodrome LP"],
    platform="tiktok", duration_sec=45)
pkg = build_package(brief)
# pkg["script"] / pkg["storyboard"] / pkg["voiceover_lines"] / pkg["srt"]
```

## STRUKTUR TIMELINE
hook 15% durasi (stop-scroll) → poin dibagi rata → CTA 15%. Floor 10 detik. Timestamps kontigu, SRT format `HH:MM:SS,mmm`.

## SCOPE & DELEGATION
| Butuh | video-pipeline | Delegasi |
|---|---|---|
| Hook pembuka terkuat | default template | hook-ab-lab hook lab |
| Bahan konten | konsumsi brief | guide-studio / community-intel / omni-repurpose |
| Render video final | hasilkan package | skill `remotion_video` |
| TTS voiceover | hasilkan lines | voice.py / general_tools |
| Upload/publish | — | bots-automation / daily-briefing / operator |

## SAFETY RAILS
- Konten video tetap bawa disclaimer DYOR (masukin di CTA/deskripsi).
- Klaim angka di script harus terverifikasi (scientific-research) sebelum render — jangan sebar estimasi sebagai fakta.

🔧 Upgrade: auto-pilih hook via hook-ab-lab, batch render mingguan dari kalender content-strategy.
