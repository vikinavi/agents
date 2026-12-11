#!/usr/bin/env python3
"""
DREAMWELL Growth OS — voice-pipeline smoke test.

Evidence for the locked-voice-architecture amendment in the Growth OS plan:

  - Deepgram Nova-3 *Multilingual* (no language param) officially supports only
    10 languages (en, es, fr, de, hi, it, ja, nl, ru, pt) — Tamil is NOT among
    them, so the plan's "use the multilingual model" line cannot serve Tamil.
  - Nova-3 does support Tamil as a per-language model (model=nova-3, language=ta),
    with an improved streaming model shipped Aug 2026.
  - Cartesia Sonic 3.5 lists Tamil (ta) among its 42 languages.

This script closes the loop with both vendors directly (REST, stdlib only):

  1. Cartesia: list the voice catalog, isolate public Tamil voices.
  2. Cartesia: synthesize the Tamil / English / code-switch sample sentences
     with a Tamil voice (mirrors the pilot script: one voice, three languages).
  3. Deepgram: transcribe every generated audio file in three STT modes:
       multilingual : model=nova-3, no language param (auto-detect, no Tamil)
       tamil        : model=nova-3, language=ta
       english      : model=nova-3, language=en
  4. Score transcripts against the source text (word-level Levenshtein) and
     write results/report.md (committable evidence) + results/report.json.
     Audio goes to results/audio/ (gitignored).

Credentials come from the environment or dreamwell/.env (gitignored):
  DEEPGRAM_API_KEY   — console.deepgram.com ($200 free credit, no card)
  CARTESIA_API_KEY   — play.cartesia.ai/keys (free tier includes credits)

Usage:
  python3 dreamwell/smoke_test.py [--model sonic-3.5] [--voices 2] [--skip-stt]
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
AUDIO = RESULTS / "audio"

CARTESIA_BASE = "https://api.cartesia.ai"
CARTESIA_VERSION = "2024-11-13"  # dated API version header required by docs
DEEPGRAM_LISTEN = "https://api.deepgram.com/v1/listen"

# One CEO-voicemail-flavoured sentence per language mode (see README for
# transliterations). ta-en mirrors real Indian SME code-switch: English
# business terms embedded in Tamil.
SAMPLES = {
    "ta": (
        "வணக்கம். இன்றைய விற்பனை அறிக்கையை காட்டு. "
        "நேற்றை விட இன்று வரவு எப்படி இருக்கிறது?"
    ),
    "en": (
        "Hello. Show me today's sales report. "
        "How does today's revenue compare with yesterday?"
    ),
    "ta-en": (
        "வணக்கம். இந்த மாதம் revenue எப்படி இருக்கு? "
        "Last week invoice எல்லாம் clear ஆகிவிட்டதா, or pending balance இன்னும் இருக்கா?"
    ),
}

STT_MODES = [
    ("multilingual", None),  # model=nova-3, no language param
    ("tamil", "ta"),
    ("english", "en"),
]


# ---------------------------------------------------------------- utilities

def http(method, url, *, headers=None, data=None, timeout=120):
    """Return (status, body_bytes) — never raises on HTTP error codes."""
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except urllib.error.URLError as e:
        return 0, str(e).encode()


def clip(text, n=120):
    text = (text or "").replace("\n", " ").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


def load_keys():
    keys = {}
    env_file = HERE / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                keys[k.strip()] = v.strip().strip('"').strip("'")
    return {
        "deepgram": os.environ.get("DEEPGRAM_API_KEY") or keys.get("DEEPGRAM_API_KEY") or "",
        "cartesia": os.environ.get("CARTESIA_API_KEY") or keys.get("CARTESIA_API_KEY") or "",
    }


def _levenshtein(a, b):
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def word_similarity(reference, hypothesis):
    """0.0–1.0 word-level similarity (order-aware, Unicode word chars)."""
    norm = lambda s: re.sub(r"[^\w\s]", " ", (s or "").lower()).split()
    r, h = norm(reference), norm(hypothesis or "")
    if not r:
        return 0.0
    return round(1.0 - _levenshtein(r, h) / max(len(r), len(h)), 3)


# ------------------------------------------------------------------ vendors

def cartesia_voices(key, limit):
    """Page through the Cartesia catalog and keep public Tamil voices."""
    headers = {"X-API-Key": key, "Cartesia-Version": CARTESIA_VERSION}
    voices = []
    tamil = []
    cursor = None
    pages = 0
    while pages < 40 and len(tamil) < limit:
        pages += 1
        url = f"{CARTESIA_BASE}/voices?limit=100"
        if cursor:
            url += "&starting_after=" + cursor
        status, body = http("GET", url, headers=headers)
        if status != 200:
            sys.exit(f"Cartesia /voices failed (HTTP {status}): {clip(body.decode('utf-8', 'replace'), 300)}")
        data = json.loads(body)
        if isinstance(data, dict):
            batch = data.get("data")
            if batch is None:
                batch = data.get("voices")
            if batch is None and isinstance(data.get("id"), str):
                batch = [data]
            cursor = data.get("next_page") or None
            has_more = bool(data.get("has_more")) and bool(cursor)
        elif isinstance(data, list):
            batch = data
            cursor = None
            has_more = False
        else:
            batch = []
            cursor = None
            has_more = False
        if not isinstance(batch, list):
            batch = []
        for v in batch:
            if not isinstance(v, dict):
                continue
            voices.append(v)
            lang = str(v.get("language", "")).lower()
            public = v.get("is_public", True)
            status_ok = v.get("status", "active") == "active"
            if lang in {"ta", "tamil"} and public and status_ok:
                tamil.append(v)
                if len(tamil) >= limit:
                    break
        if not has_more:
            break
    print(f"Cartesia catalog: {len(voices)} voices over {pages} page(s), {len(tamil)} public Tamil voices")
    if not tamil:
        langs = sorted({str(v.get("language", "?")) for v in voices})
        sys.exit(
            "No public Tamil voices found in the catalog.\n"
            f"Languages present: {', '.join(langs)}\n"
            "Browse/audition Tamil voices at https://www.cartesia.ai/languages/tamil "
            "and pass a voice id via --voice-id."
        )
    for v in tamil[:limit]:
        print(f"  - {v.get('name')}  ({v['id']})")
    return tamil[:limit]


def cartesia_tts(key, model, voice_id, text, out_path, language=None):
    """Synthesize 24 kHz PCM wav. Returns (path, error)."""
    payload = {
        "model_id": model,
        "transcript": text,
        "voice": {"mode": "id", "id": voice_id},
        "output_format": {
            "container": "wav",
            "encoding": "pcm_s16le",
            "sample_rate": 24000,
        },
    }
    if language:
        payload["language"] = language
    status, body = http(
        "POST", f"{CARTESIA_BASE}/tts/bytes",
        headers={
            "X-API-Key": key,
            "Cartesia-Version": CARTESIA_VERSION,
            "Content-Type": "application/json",
        },
        data=json.dumps(payload).encode("utf-8"),
    )
    if status == 200 and body:
        path = out_path.with_suffix(".wav")
        path.write_bytes(body)
        return path, None
    return None, f"HTTP {status}: {clip(body.decode('utf-8', 'replace'), 300)}"


def deepgram_stt(key, audio_path, language):
    params = "model=nova-3&smart_format=true"
    if language:
        params += f"&language={language}"
    ctype = "audio/mpeg" if audio_path.suffix == ".mp3" else "audio/wav"
    status, body = http(
        "POST", f"{DEEPGRAM_LISTEN}?{params}",
        headers={"Authorization": f"Token {key}", "Content-Type": ctype},
        data=audio_path.read_bytes(),
    )
    if status != 200:
        return None, f"HTTP {status}: {clip(body.decode('utf-8', 'replace'), 300)}"
    data = json.loads(body)
    channels = data.get("results", {}).get("channels") or [{}]
    alternatives = channels[0].get("alternatives") or [{}]
    return alternatives[0].get("transcript", ""), None


# --------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--model", default="sonic-3.5", help="Cartesia model id")
    ap.add_argument("--voices", type=int, default=2, help="Tamil voices to audition")
    ap.add_argument("--voice-id", default=None, help="skip catalog lookup, use this id")
    ap.add_argument("--skip-stt", action="store_true", help="synthesize only, no Deepgram calls")
    args = ap.parse_args()

    keys = load_keys()
    missing = [name for name, k in keys.items() if not k]
    if missing:
        sys.exit(
            "Missing API key(s): "
            + ", ".join(f"{m.upper()}_API_KEY" for m in missing)
            + "\nPut them in dreamwell/.env (see dreamwell/.env.example) or the environment."
        )

    RESULTS.mkdir(parents=True, exist_ok=True)
    AUDIO.mkdir(parents=True, exist_ok=True)
    started = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())

    # 1-2. Tamil voices + synthesis ----------------------------------------
    if args.voice_id:
        voices = [{"id": args.voice_id, "name": "cli-specified"}]
    else:
        voices = cartesia_voices(keys["cartesia"], args.voices)

    rows = []          # (sample, voice, stt_mode, similarity, transcript, error)
    for voice in voices:
        vid, vname = voice["id"], voice.get("name", "?")
        for mode, text in SAMPLES.items():
            audio_path = AUDIO / f"{mode}__{vname.replace(' ', '_')}"
            spoken = "ta" if mode.startswith("ta") else "en"
            path, err = cartesia_tts(keys["cartesia"], args.model, vid, text, audio_path, spoken)
            if err:
                print(f"  TTS FAIL  [{mode}/{vname}]: {err}")
                rows.append((mode, vname, "tts", None, "", err))
                continue
            print(f"  TTS ok    [{mode}/{vname}] -> {path.name} ({path.stat().st_size} bytes)")
            if args.skip_stt:
                continue

            # 3. Deepgram in all three STT modes -----------------------------
            for stt_mode, lang in STT_MODES:
                transcript, err = deepgram_stt(keys["deepgram"], path, lang)
                if err:
                    print(f"    STT FAIL [{stt_mode}]: {err}")
                    rows.append((mode, vname, stt_mode, None, "", err))
                    continue
                sim = word_similarity(text, transcript)
                print(f"    STT {stt_mode:<12} sim={sim:<5} {clip(transcript, 80)}")
                rows.append((mode, vname, stt_mode, sim, transcript, None))

    # 4. Report --------------------------------------------------------------
    stamp = time.strftime("%Y-%m-%dT%H%M%SZ", time.gmtime())
    json_out = {
        "started_utc": started,
        "cartesia_model": args.model,
        "voices": [{"id": v["id"], "name": v.get("name")} for v in voices],
        "samples": SAMPLES,
        "stt_modes": {m: l for m, l in STT_MODES},
        "rows": [
            {"sample": s, "voice": v, "stt_mode": m, "similarity": sim,
             "transcript": t, "error": e}
            for s, v, m, sim, t, e in rows
        ],
    }
    (RESULTS / "report.json").write_text(
        json.dumps(json_out, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# Growth OS voice-pipeline smoke test",
        "",
        f"- Run: {started}",
        f"- Cartesia model: `{args.model}`; voices: "
        + ", ".join(f"{v.get('name')} (`{v['id']}`)" for v in voices),
        "- Deepgram model: `nova-3` in three modes — multilingual (no language), "
        "`language=ta`, `language=en`",
        "",
        "## Scoring",
        "",
        "word-similarity = 1 − levenshtein(words) / max(words), full transcripts in "
        "`report.json`.",
        "",
        "| sample | voice | stt mode | similarity | transcript / error |",
        "|---|---|---|---|---|",
    ]
    for s, v, m, sim, t, e in rows:
        val = f"{sim}" if sim is not None else "—"
        body = clip(t) if not e else f"**{e}**"
        lines.append(f"| {s} | {v} | {m} | {val} | {body} |")
    lines += [
        "",
        "## Reading the results",
        "",
        "- `ta` + multilingual is the control: Nova-3 Multilingual has no Tamil, so a",
        "  near-zero score confirms the architecture gap. The decision then rests on",
        "  `ta` + `language=ta` and on the `ta-en` rows.",
        "- Mark each mode `usable` / `usable with repeats` / `not usable` per the",
        "  Growth OS Phase-4 rubric, then amend the locked voice architecture:",
        "  `en` → nova-3, `ta` → nova-3 + language=ta, `ta-en` → decided by this test",
        "  (fallback: a second STT vendor for that mode only).",
    ]
    (RESULTS / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"\nReport: {RESULTS / 'report.md'}")
    print(f"JSON:   {RESULTS / 'report.json'}")
    print("Audio:  " + str(AUDIO) + " (gitignored)")


if __name__ == "__main__":
    main()
