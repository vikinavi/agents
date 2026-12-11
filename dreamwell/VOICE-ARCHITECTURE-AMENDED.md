# Voice architecture (amended)

**Status:** supersedes the "Voice architecture (locked)" section of the
DREAMWELL Growth OS implementation plan (11 Dec 2026).
**Evidence:** `dreamwell/results/report.md`, live run 11 Dec 2026 — 9 Cartesia
syntheses, 27 Deepgram transcriptions, three Tamil voices, zero API failures.
**Change:** one paragraph. Everything else in the locked section stands.

## What changed and why

The plan locked the pipeline as *Deepgram Nova-3 multilingual → one text model
→ Cartesia*, with the instruction "use the multilingual model; monolingual
Deepgram is the wrong product for Tamil plus English."

Vendor documentation and the live run both contradict that instruction:

- Nova-3 Multilingual supports ten languages (en, es, fr, de, hi, it, ja, nl,
  ru, pt). **Tamil is not one of them.**
- On Tamil audio the multilingual model returned an **empty transcript for
  3 of 3 voices** (word-similarity 0.00).
- Nova-3 with `language=ta` returned **0.97–1.00** on the same audio.

The pipeline itself is unchanged. Only the STT language mode is now selected
per meeting from the tenant's `VoiceProfile.language`.

## Amended pipeline

One pipeline per meeting:

1. LiveKit carries the audio.
2. **Deepgram Nova-3 streams speech to text, in the mode chosen from
   `VoiceProfile.language`** (table below). This is still one Deepgram stream
   and one Deepgram bill per meeting.
3. The router picks exactly one text model: Grok, Gemini, or OpenAI chat.
4. That model may call Hermes for facts and for proposals.
5. Cartesia speaks as tokens arrive. The voice id comes from the tenant profile
   and does not change when the model changes.

| `VoiceProfile.language` | Deepgram request | Evidence | Verdict |
|---|---|---|---|
| `en` | `model=nova-3`, `language=en` | 1.00 on 3 of 3 voices | usable |
| `ta` | `model=nova-3`, `language=ta` | 0.97–1.00 on 3 of 3 voices | usable |
| `ta-en` | `model=nova-3`, `language=ta` | 0.51 word-similarity; Tamil fluent, English terms transliterated into Tamil script | usable with caveat — see below |

`nova-3` with no `language` parameter is **never** used for a meeting whose
profile language is `ta` or `ta-en`.

## The code-switch caveat

On `ta-en` audio, `language=ta` captured the Tamil accurately and rendered the
English business terms in Tamil script: *revenue → ரெவென்யூ*, *invoice →
இன்வைஸ்*, *clear → கிளியர்*. The alternatives are worse: multilingual drops
every Tamil word, `language=en` drops every Tamil word.

`ta-en` therefore ships on `language=ta` as the default, with two gates:

- **Phase 2 gate:** confirm the selected text model reads transliterated English
  terms correctly in a live turn. If it does not, `ta-en` is refused at
  `POST /v1/meetings` rather than served badly.
- **Phase 4 fallback:** an Indic-specialist STT for the `ta-en` mode only. The
  plan's non-goals bar a second **TTS** vendor; they do not bar a second STT
  vendor.

`ta-en` remains a recognition hint, not a quality promise, and is not a public
claim until the pilot says otherwise.

## Tenant voice (internal tenant seed)

| Field | Value |
|---|---|
| `cartesia_voice_id` | `fb7d8d97-9730-4165-bd79-36b5ce61b5f2` |
| Voice | Janani – Calm Professional |
| Language | `ta` |
| Gender | feminine |
| Catalog status | public, active, not Pro |
| Chosen by | founder, 11 Dec 2026, by ear |

The id is stored on `VoiceProfile`. It is a seed value for the internal
Dreamwell tenant, editable in Super Admin without a redeploy.

## Limits of this evidence

- **Batch, not streaming.** The run used Deepgram's pre-recorded REST endpoint.
  Production uses streaming. The streaming failure mode for Tamil on
  multilingual may differ (garbage rather than blank) but cannot be success:
  the model has no Tamil.
- **Synthetic audio.** Cartesia output is clean studio speech. Real CEO speech
  carries accents, noise, and hesitation.
- **One sentence per mode**, three of ten Tamil voices.

**First Phase 2 acceptance test:** repeat the three samples through the
streaming Deepgram plugin with a live human speaker, Tamil and English, before
any external tenant is invited.

## Phase 2 acceptance criteria (replacing the original set)

1. A tenant with `language=ta` holds a Tamil meeting and the transcript is
   usable to the founder's ear.
2. A tenant with `language=en` holds an English meeting and the transcript is
   usable.
3. A `ta-en` meeting either reads transliterated English terms correctly in the
   model's reply, or is refused at start. It is never served silently wrong.
4. No meeting request is sent to Deepgram without a `language` parameter.
5. A user from tenant B cannot join tenant A's room.
6. A Starter fixture cannot select a second model; a Growth fixture cannot
   select OpenAI.
7. The CEO can talk over the agent and synthesis stops.
8. A forced error on the first model calls the next allowed model once; the
   ledger shows two cost rows and one customer minute debit.
9. Start at zero remaining minutes creates no LiveKit room; a live meeting
   disconnects on the tick that exhausts the balance.
10. Switching the selected model leaves the room, Deepgram, Cartesia voice, and
    Hermes on the same path.
