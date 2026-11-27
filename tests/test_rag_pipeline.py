from src.rag_pipeline import (
    answer_request, catalog_vocab, explanation_is_grounded, validate_profile,
)
from src.recommender import load_songs

SONGS = load_songs("data/songs.csv")
VOCAB = catalog_vocab(SONGS)


class FakeClient:
    """Stands in for Gemini: first call returns the profile JSON, second returns the explanation."""

    def __init__(self, *replies):
        self.replies = list(replies)

    def ask(self, prompt):
        return self.replies.pop(0)


def test_validate_profile_accepts_catalog_values():
    p = validate_profile('{"genre": "lofi", "mood": "chill", "energy": 0.3}', VOCAB)
    assert p == {"genre": "lofi", "mood": "chill", "energy": 0.3}


def test_validate_profile_drops_invented_values():
    assert validate_profile('{"genre": "klingon opera", "mood": "joyful", "energy": 0.5}', VOCAB) is None


def test_validate_profile_rejects_garbage_and_bad_energy():
    assert validate_profile("sorry, I can't help", VOCAB) is None
    p = validate_profile('```json\n{"genre": "pop", "mood": null, "energy": 7}\n```', VOCAB)
    assert p["genre"] == "pop" and p["energy"] == 0.5


def test_pipeline_ok_uses_scorer():
    client = FakeClient('{"genre": "lofi", "mood": "chill", "energy": 0.35}', "Try Library Rain.")
    result = answer_request("calm study music", SONGS, client)
    assert result["status"] == "ok"
    assert result["results"][0][0]["genre"] == "lofi"


def test_pipeline_refuses_when_nothing_maps():
    client = FakeClient('{"genre": null, "mood": null, "energy": null}')
    assert answer_request("klingon dog birthday", SONGS, client)["status"] == "refused"


def test_pipeline_refuses_empty_request():
    assert answer_request("   ", SONGS, FakeClient())["status"] == "refused"


def test_ungrounded_explanation_falls_back_to_template():
    client = FakeClient('{"genre": "lofi", "mood": "chill", "energy": 0.35}', "You would also love Sunrise City!")
    result = answer_request("study", SONGS, client)
    assert result["grounded"] is False
    assert "Sunrise City" not in result["explanation"]


def test_grounding_check_allows_retrieved_titles():
    results = [(SONGS[0], 3.0, "x")]
    assert explanation_is_grounded(f"Play {SONGS[0]['title']}", results, SONGS)
    assert not explanation_is_grounded(f"Play {SONGS[1]['title']}", results, SONGS)
