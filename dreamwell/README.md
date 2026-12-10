# DREAMWELL Growth OS — voice-pipeline experiments

Branch `growth-os/voice-pipeline` on the `vikinavi/agents` fork. This directory
holds Dreamwell-specific work on top of the LiveKit Agents framework; `main`
stays clean tracking upstream `livekit/agents`.

## Why this exists

The Growth OS implementation plan locks the voice pipeline as
*Deepgram Nova-3 multilingual + one text model + Cartesia*. Vendor facts
(verified 10 Dec 2026):

- **Nova-3 Multilingual** (no `language` param) supports exactly 10 languages —
  en, es, fr, de, hi, it, ja, nl, ru, pt. **Tamil is not among them.**
- **Nova-3 per-language Tamil** (`model=nova-3`, `language=ta`) exists, with an
  improved streaming model shipped Aug 2026.
- **Cartesia Sonic 3.5** lists Tamil (`ta`) among its 42 languages.

So the plan's "use the multilingual model" line cannot serve Tamil meetings.
This experiment produces the evidence to amend the architecture to per-mode
model selection — before any vendor account is opened for Phase 2.

## What the smoke test does

`smoke_test.py` (stdlib only, no repo dependencies):

1. Lists the Cartesia voice catalog and isolates public **Tamil voices**.
2. Synthesizes three sample sentences with a Tamil voice — one per profile
   mode (`ta`, `en`, `ta-en`), mirroring the pilot script (one voice, three
   languages).
3. Sends each generated audio to **Deepgram in three STT modes**:
   `multilingual` (no language), `language=ta`, `language=en`.
4. Scores transcripts against the source text and writes
   `results/report.md` (committable evidence) + `results/report.json`.

The Tamil samples spoken by Cartesia and transcribed by Deepgram close the
loop with no external audio assets.

### Sample sentences

| mode | text | meaning |
|---|---|---|
| `ta` | வணக்கம். இன்றைய விற்பனை அறிக்கையை காட்டு. நேற்றை விட இன்று வரவு எப்படி இருக்கிறது? | Hello. Show today's sales report. How is today's revenue vs yesterday? |
| `en` | Hello. Show me today's sales report. How does today's revenue compare with yesterday? | — |
| `ta-en` | வணக்கம். இந்த மாதம் revenue எப்படி இருக்கு? Last week invoice எல்லாம் clear ஆகிவிட்டதா, or pending balance இன்னும் இருக்கா? | Hello. How's this month's revenue? Are last week's invoices cleared, or is there a pending balance? |

## Setup

```bash
# 1. Get keys (both free):
#    Deepgram : https://console.deepgram.com   ($200 free credit, no card)
#    Cartesia : https://play.cartesia.ai/keys  (free tier credits)
# 2. Copy and fill in:
cp dreamwell/.env.example dreamwell/.env
#    DEEPGRAM_API_KEY=...
#    CARTESIA_API_KEY=...

# 3. Run:
python3 dreamwell/smoke_test.py              # default: sonic-3.5, 2 Tamil voices
python3 dreamwell/smoke_test.py --voices 3   # audition more voices
python3 dreamwell/smoke_test.py --model sonic-3.6
```

Approximate cost per full run: ~600 TTS characters + ~30 seconds of STT —
well inside both free tiers.

## Decision this feeds (Growth OS plan, Voice architecture)

Mark each mode `usable` / `usable with repeats` / `not usable`:

- `en` → nova-3 (monolingual or multilingual — both fine)
- `ta` → nova-3 with `language=ta`
- `ta-en` → decided by this test; if `language=ta` mangles embedded English
  and multilingual can't see Tamil at all, the fallback is a **second STT
  vendor for that mode only** (e.g. an Indic-specialist STT; the plan's
  non-goals bar a second *TTS* vendor, not a second STT vendor).

Also audition the Tamil Cartesia voices (step 1) and pick the
`cartesia_voice_id` for the internal tenant's VoiceProfile.
