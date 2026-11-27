"""Applied AI layer: plain-English request -> Gemini profile -> existing scorer -> grounded explanation."""

import json
import logging
import os
import re
from typing import Dict, List, Optional

from src.recommender import load_songs, recommend_songs

logger = logging.getLogger("musicrag")

MIN_TOP_SCORE = 1.5  # guardrail: below this the catalog has nothing that really fits
REFUSAL = "I can't match that request to anything in the catalog. Try describing a genre, mood, or energy level."


def setup_logging(path: str = "logs/app.log") -> None:
    """Send logs to a file so the terminal output stays clean."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    logging.basicConfig(filename=path, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def catalog_vocab(songs: List[Dict]) -> Dict[str, List[str]]:
    """Return the sorted genres and moods that actually exist in the catalog."""
    return {
        "genres": sorted({s["genre"] for s in songs}),
        "moods": sorted({s["mood"] for s in songs}),
    }


def build_parse_prompt(request: str, vocab: Dict[str, List[str]]) -> str:
    """Constrained prompt: Gemini may only answer with catalog genres/moods or null."""
    return (
        "Convert a music request into a JSON profile. Reply with ONLY JSON, no prose.\n"
        f'Allowed genres: {", ".join(vocab["genres"])}\n'
        f'Allowed moods: {", ".join(vocab["moods"])}\n'
        'Format: {"genre": <allowed genre or null>, "mood": <allowed mood or null>, "energy": <number 0.0-1.0 or null>}\n'
        "Use null when the request does not clearly map to an allowed value. Never invent values.\n"
        f"Request: {request}"
    )


def validate_profile(raw: str, vocab: Dict[str, List[str]]) -> Optional[Dict]:
    """Input validation: parse Gemini's JSON and drop anything outside the catalog. None if unusable."""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    genre = data.get("genre") if data.get("genre") in vocab["genres"] else None
    mood = data.get("mood") if data.get("mood") in vocab["moods"] else None
    energy = data.get("energy")
    if not isinstance(energy, (int, float)) or isinstance(energy, bool) or not 0.0 <= energy <= 1.0:
        energy = None
    if genre is None and mood is None:
        return None  # nothing grounded in the catalog
    return {"genre": genre, "mood": mood, "energy": 0.5 if energy is None else float(energy)}


def build_explain_prompt(request: str, results: list) -> str:
    """Prompt that shows Gemini ONLY the retrieved songs and their scoring reasons."""
    lines = []
    for song, score, why in results:
        lines.append(f"- {song['title']} by {song['artist']} ({song['genre']}/{song['mood']}, energy {song['energy']}): {why}")
    return (
        f'A user asked: "{request}"\n'
        "Here are the ONLY songs you may mention, with the reasons they scored well:\n"
        + "\n".join(lines)
        + "\nWrite 2-3 friendly sentences recommending these songs. Mention only songs from this list "
        "and use only the facts above. Do not add any other songs, artists, or details."
    )


def explanation_is_grounded(text: str, results: list, songs: List[Dict]) -> bool:
    """Output guardrail: the explanation must not name any catalog song that was not retrieved."""
    retrieved = {s["title"].lower() for s, _, _ in results}
    lowered = text.lower()
    return not any(s["title"].lower() in lowered for s in songs if s["title"].lower() not in retrieved)


def template_explanation(results: list) -> str:
    """Plain fallback used when Gemini is unavailable or its answer fails the grounding check."""
    return " ".join(f"{s['title']} by {s['artist']} ({why})." for s, _, why in results[:3])


def answer_request(request: str, songs: List[Dict], client, k: int = 3) -> Dict:
    """Full pipeline. Returns a dict with status 'ok' or 'refused' plus profile, results and explanation."""
    request = request.strip()
    if not request:
        return {"status": "refused", "reason": "empty request", "message": "Please type a request."}

    vocab = catalog_vocab(songs)
    profile = validate_profile(client.ask(build_parse_prompt(request, vocab)), vocab)
    if profile is None:
        logger.info("REFUSED (no valid profile): %r", request)
        return {"status": "refused", "reason": "no valid profile", "message": REFUSAL}

    results = recommend_songs(profile, songs, k)
    top_score = results[0][1]
    if top_score < MIN_TOP_SCORE:
        logger.info("REFUSED (top score %.2f < %.1f): %r", top_score, MIN_TOP_SCORE, request)
        return {"status": "refused", "reason": "low top score", "profile": profile, "message": REFUSAL}

    explanation = client.ask(build_explain_prompt(request, results))
    grounded = explanation_is_grounded(explanation, results, songs)
    if not grounded or not explanation:
        logger.warning("Explanation failed grounding check for %r; using template", request)
        explanation = template_explanation(results)
    logger.info("OK %r -> %s (top %.2f, grounded=%s)", request, profile, top_score, grounded)
    return {"status": "ok", "profile": profile, "results": results, "explanation": explanation, "grounded": grounded}
