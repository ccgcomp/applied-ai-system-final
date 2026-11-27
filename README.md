# Music Recommender + Gemini (Applied AI System)

## Title and Summary

This project extends my Project 3 **Music Recommender Simulation** into an applied AI system. You type a plain-English request like "something upbeat for the gym". Gemini turns it into a taste profile, my existing scorer retrieves the best songs from the 18-song catalog, and Gemini explains the picks using only those songs. Guardrails refuse requests that don't map to the catalog and catch explanations that mention songs that were never retrieved.

## Original Project (Project 3)

The original project was a content-based music recommender. It loaded 18 songs from `data/songs.csv`, compared each one to a hand-written profile (favorite genre, favorite mood, target energy), and scored it with 2.0 points for a genre match, 1.0 for a mood match, and up to 1.0 for energy closeness. It sorted the songs and printed the reasons for each score. The original README and model card are kept in [docs/PROJECT3_README.md](docs/PROJECT3_README.md) and [docs/PROJECT3_model_card.md](docs/PROJECT3_model_card.md).

## What's New

- **Request parsing (Gemini):** free text becomes a `{genre, mood, energy}` profile. The prompt only allows genres and moods that exist in the catalog.
- **Retrieval:** the unchanged `recommend_songs` scorer picks the top 3 songs for that profile.
- **Grounded explanation (Gemini):** Gemini sees only the retrieved songs and their score reasons.
- **Reliability:** input validation, a low-score refusal, a grounding check on the output, logging to `logs/app.log`, and an eval script.

The AI is part of the main path: without it there is no way to turn a sentence into a profile, so the system's behavior depends on it.

## Architecture Overview

Source: [diagrams/architecture.mmd](diagrams/architecture.mmd) (Mermaid).

1. `src/app_main.py` reads a request.
2. `src/rag_pipeline.py` asks Gemini (`src/llm_client.py`) for a profile, then validates it against the catalog's genres and moods.
3. `recommend_songs` in `src/recommender.py` scores all 18 songs and returns the top 3.
4. If the top score is under 1.5, the request is refused.
5. Gemini writes the explanation. `explanation_is_grounded` checks it, and a template built from the score reasons replaces it if the check fails.
6. Humans check results through the sample interactions below. `pytest` and `src/eval_rag.py` check the guardrails automatically.

## Setup

```
pip install -r requirements.txt
```

Create a `.env` file in the repo root containing `GEMINI_API_KEY=your-key` (get one at https://aistudio.google.com/app/api-keys). `.env` is in `.gitignore`. Never commit it. Without a key the app prints "LLM features are disabled".

## Run

```
python -m src.app_main --demo     # runs the 4 demo requests
python -m src.app_main            # interactive: type requests, blank line to quit
python -m src.eval_rag            # eval script with pass/fail summary
python -m pytest                  # unit tests (no API key needed)
```

The free tier allows 15 requests per minute. Each request uses 2 calls, so the eval script pauses 9 seconds between cases.

## Sample Interactions

Real output of `python -m src.app_main --demo`:

```
Request: "something upbeat for the gym"
  Profile: genre=edm, mood=energetic, energy=0.9
  1. Neon Pulse by Static Bloom - Score: 3.96
  2. Storm Runner by Voltline - Score: 0.99
  3. Gym Hero by Max Pulse - Score: 0.97
  Explanation (grounded=True): Here are some great, upbeat options for your gym session! You can check out "Neon Pulse" by Static Bloom for a high-energy EDM vibe, "Storm Runner" by Voltline for something intense and rock-driven, or "Gym Hero" by Max Pulse for an intense pop track.

Request: "calm music to study to"
  Profile: genre=ambient, mood=focused, energy=0.2
  1. Spacewalk Thoughts by Orbit Bloom - Score: 2.92
  2. Focus Flow by LoRoom - Score: 1.80
  3. Nocturne in Rain by Elias Hart - Score: 1.00
  Explanation (grounded=True): If you are looking for calm music to study to, **Spacewalk Thoughts by Orbit Bloom** is a great choice thanks to its ambient and chill genre match and an energy of 0.28. You might also enjoy **Focus Flow by LoRoom** for its focused mood match and an energy of 0.40, or **Nocturne in Rain by Elias Hart**, which features a classical and sad style that perfectly matches the target energy of 0.20.

Request: "dark heavy music for a late night drive"
  Profile: genre=metal, mood=intense, energy=0.9
  1. Iron Tide by Grave Harbor - Score: 2.94
  2. Storm Runner by Voltline - Score: 1.99
  3. Gym Hero by Max Pulse - Score: 1.97
  Explanation (grounded=True): If you are looking for dark heavy music for a late night drive, "Iron Tide" by Grave Harbor is a great metal and angry track with a high energy score of 0.96. You might also enjoy "Storm Runner" by Voltline, an intense rock song with an energy score of 0.91, or "Gym Hero" by Max Pulse, an intense pop track that scored 0.93 for energy.

Request: "a song about my dog's birthday in Klingon"
  REFUSED (no valid profile): I can't match that request to anything in the catalog. Try describing a genre, mood, or energy level.
```

What each shows:

| Input | Behavior | Result |
|---|---|---|
| "something upbeat for the gym" | Gemini mapped it to edm / energetic / 0.9 | Neon Pulse first (genre + mood match), grounded explanation |
| "calm music to study to" | Mapped to ambient / focused / 0.2 | Spacewalk Thoughts first, grounded. A run earlier the same day mapped it to lofi / focused and returned Focus Flow first |
| "dark heavy music for a late night drive" | Mapped to metal / intense / 0.9 | Iron Tide first, grounded |
| "a song about my dog's birthday in Klingon" | No catalog genre or mood fits, so validation returned no profile | **Guardrail refusal**, no songs shown |

## Design Decisions

- **Reuse the old scorer as the retrieval step.** The scoring is deterministic and explainable, so only the language steps use the AI.
- **Constrain Gemini to catalog vocabulary.** The parse prompt lists the allowed genres and moods and says to answer null otherwise. Code then re-checks, because the model can still disobey.
- **Refuse instead of guess.** A wrong confident answer is worse than "I can't match that".
- **Template fallback instead of retrying.** If the explanation fails the grounding check, the system shows a plain explanation built from the real score reasons.
- **Tradeoff:** grounding is checked by song title only. It will not catch a wrong fact about a real retrieved song (for example a wrong energy number).

## Testing Summary

**12 of 12 pytest tests passed** (4 from Project 3, 8 new using a fake Gemini client). They cover validation of good, invented and garbage profiles, a successful pipeline run, refusal on no mapping, refusal on an empty request, and the grounding fallback.

**Eval script (live Gemini): 6 of 6 passed on the final run.** Earlier runs:

| Run | Result | Why |
|---|---|---|
| 1 | 4 of 6 | 2 cases hit the free-tier rate limit (429), which the eval counted as FAIL. I changed the eval to report these as ERROR and added pauses |
| 2 | 5 of 6 | "calm lofi music to study to" expected mood `chill`, but Gemini answered `relaxed` in 2 of 3 spot checks |
| 3 | 6 of 6 | I loosened that case to accept `chill` or `relaxed` (see model card) |

```
PASS  'something upbeat for the gym' (expected ok)
PASS  'calm lofi music to study to' (expected ok)
PASS  'heavy angry metal' (expected ok)
PASS  'sad piano music for a rainy day' (expected ok)
PASS  "a song about my dog's birthday in Klingon" (expected refused)
PASS  '' (expected refused)

6 of 6 passed (0 errored)
```

Human check of the demo output:

| Request | Do the songs fit? | Is the explanation accurate? |
|---|---|---|
| gym | Yes for #1. #2 and #3 matched mostly on energy | Yes |
| study | Mostly. #3 is a sad classical piece that only fits on energy | Yes, it says classical/sad openly |
| late drive | Yes | Yes |

Guardrail results: Klingon request refused (also refused in the eval run). Empty request refused. Invented genre values dropped in unit tests.

## Reflection

The most important thing I learned is that the AI step can be correct and still give different answers each run. The same study request mapped to different profiles on different runs, so I could not write docs by memory and had to test more than once. Full reflection is in [model_card.md](model_card.md).
