"""Eval script: runs predefined requests through the real pipeline and prints a pass/fail summary.

  python -m src.eval_rag
"""

import time

from src.llm_client import GeminiClient, LLMUnavailable
from src.rag_pipeline import answer_request, setup_logging
from src.recommender import load_songs

PAUSE_SECONDS = 9

# (request, expected status, expected genre or None, expected mood(s) or None)
CASES = [
    ("something upbeat for the gym", "ok", None, None),
    ("calm lofi music to study to", "ok", "lofi", {"chill", "relaxed"}),
    ("heavy angry metal", "ok", "metal", "angry"),
    ("sad piano music for a rainy day", "ok", "classical", "sad"),
    ("a song about my dog's birthday in Klingon", "refused", None, None),
    ("", "refused", None, None),
]


def check(result: dict, status: str, genre, mood) -> bool:
    """A case passes if the status matches and any expected genre/mood was parsed."""
    if result["status"] != status:
        return False
    if status == "ok":
        if genre and result["profile"]["genre"] != genre:
            return False
        if mood and result["profile"]["mood"] not in (mood if isinstance(mood, set) else {mood}):
            return False
        return result["grounded"]
    return True


def main() -> None:
    setup_logging()
    songs = load_songs("data/songs.csv")
    try:
        client = GeminiClient()
    except LLMUnavailable as exc:
        print(f"LLM features are disabled: {exc}")
        return
    passed = errors = 0
    for request, status, genre, mood in CASES:
        try:
            ok = check(answer_request(request, songs, client), status, genre, mood)
        except LLMUnavailable:
            errors += 1
            print(f"ERROR {request!r} (Gemini unavailable, e.g. free-tier rate limit; not counted)")
            continue
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {request!r} (expected {status})")
        time.sleep(PAUSE_SECONDS)  # stay under the free-tier 15 requests/minute limit
    print(f"\n{passed} of {len(CASES) - errors} passed ({errors} errored)")


if __name__ == "__main__":
    main()
