# Growth OS voice-pipeline smoke test

- Run: 2026-12-11 09:49:41 UTC
- Cartesia model: `sonic-3.5`; voices: Karthik - Customer Assistant (`19f28c21-ae34-499f-b64a-f7b09cd9b516`), Janani - Calm Professional (`fb7d8d97-9730-4165-bd79-36b5ce61b5f2`)
- Deepgram model: `nova-3` in three modes — multilingual (no language), `language=ta`, `language=en`

## Scoring

word-similarity = 1 − levenshtein(words) / max(words), full transcripts in `report.json`.

| sample | voice | stt mode | similarity | transcript / error |
|---|---|---|---|---|
| ta | Karthik - Customer Assistant | multilingual | 0.0 |  |
| ta | Karthik - Customer Assistant | tamil | 1.0 | வணக்கம். இன்றைய விற்பனை அறிக்கையை காட்டு. நேற்றை விட இன்று வரவு எப்படி இருக்கிறது? |
| ta | Karthik - Customer Assistant | english | 0.0 |  |
| en | Karthik - Customer Assistant | multilingual | 1.0 | Hello. Show me today's sales report. How does today's revenue compare with yesterday? |
| en | Karthik - Customer Assistant | tamil | 0.034 | ஹலோ, ஷோமி டுடேஸ் சேல்ஸ் ரிப்போர்ட்ட். Howடஸ் டுடேஸ் ரெவென்யூ கம்பேர் வித் yesterday? |
| en | Karthik - Customer Assistant | english | 1.0 | Hello. Show me today's sales report. How does today's revenue compare with yesterday? |
| ta-en | Karthik - Customer Assistant | multilingual | 0.219 | In the revenue last week invoice clear pending balance |
| ta-en | Karthik - Customer Assistant | tamil | 0.511 | வணக்கம். இந்த மாதம் ரெவென்யூ எப்படி இருக்கு? லாஸ்ட் வீக் இன்வைஸ் எல்லாம் கிளியர் ஆகிவிட்டதா? ஆர் பெண்டிங் பேலன்ஸ் இன்னு… |
| ta-en | Karthik - Customer Assistant | english | 0.219 | In the revenue last week invoice clear pending balance |
| ta | Janani - Calm Professional | multilingual | 0.0 |  |
| ta | Janani - Calm Professional | tamil | 0.967 | வணக்கம் இன்றைய விற்பனை அறிக்கையைக் காட்டு நேற்றை விட இன்று வரவு எப்படி இருக்கிறது |
| ta | Janani - Calm Professional | english | 0.0 |  |
| en | Janani - Calm Professional | multilingual | 1.0 | Hello. Show me today's sales report. How does today's revenue compare with yesterday? |
| en | Janani - Calm Professional | tamil | 0.364 | Hello, ஷோமி டுடேஸ் சேல்ஸ் ரிப்போர்ட். Ho does today's revenue compare with yesterday? |
| en | Janani - Calm Professional | english | 1.0 | Hello. Show me today's sales report. How does today's revenue compare with yesterday? |
| ta-en | Janani - Calm Professional | multilingual | 0.219 | Revenue last week invoice clear pending balance |
| ta-en | Janani - Calm Professional | tamil | 0.511 | வணக்கம். இந்த மாதம் ரெவென்யூ எப்படி இருக்கு? லாஸ்ட் வீக் இன்வைஸ் எல்லாம் கிளியர் ஆகிவிட்டதா ஆர் பெண்டிங் பேலன்ஸ் இன்னும… |
| ta-en | Janani - Calm Professional | english | 0.219 | Revenue last week invoice clear pending balance |

## Reading the results

- `ta` + multilingual is the control: Nova-3 Multilingual has no Tamil, so a
  near-zero score confirms the architecture gap. The decision then rests on
  `ta` + `language=ta` and on the `ta-en` rows.
- Mark each mode `usable` / `usable with repeats` / `not usable` per the
  Growth OS Phase-4 rubric, then amend the locked voice architecture:
  `en` → nova-3, `ta` → nova-3 + language=ta, `ta-en` → decided by this test
  (fallback: a second STT vendor for that mode only).
