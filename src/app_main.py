"""Interactive / demo runner for the Music RAG system.

  python -m src.app_main                 # type requests, blank line to quit
  python -m src.app_main --demo          # run the 4 demo requests
"""

import sys

from src.llm_client import GeminiClient, LLMUnavailable
from src.rag_pipeline import answer_request, setup_logging
from src.recommender import load_songs

DEMO_REQUESTS = [
    "something upbeat for the gym",
    "calm music to study to",
    "dark heavy music for a late night drive",
    "a song about my dog's birthday in Klingon",
]


def show(request: str, result: dict) -> None:
    """Print one request and what the system did with it."""
    print(f'Request: "{request}"')
    if result["status"] == "refused":
        print(f"  REFUSED ({result['reason']}): {result['message']}\n")
        return
    p = result["profile"]
    print(f"  Profile: genre={p['genre']}, mood={p['mood']}, energy={p['energy']}")
    for rank, (song, score, why) in enumerate(result["results"], 1):
        print(f"  {rank}. {song['title']} by {song['artist']} - Score: {score:.2f}")
    print(f"  Explanation (grounded={result['grounded']}): {result['explanation']}\n")


def main() -> None:
    setup_logging()
    songs = load_songs("data/songs.csv")
    try:
        client = GeminiClient()
    except LLMUnavailable as exc:
        print(f"LLM features are disabled: {exc}")
        return
    requests = DEMO_REQUESTS if "--demo" in sys.argv else None
    while True:
        if requests is not None:
            if not requests:
                break
            request = requests.pop(0)
        else:
            request = input("What do you want to hear? (blank to quit) ").strip()
            if not request:
                break
        try:
            show(request, answer_request(request, songs, client))
        except LLMUnavailable as exc:
            print(f"  Error: {exc}\n")


if __name__ == "__main__":
    main()
