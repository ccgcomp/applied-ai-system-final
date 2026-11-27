"""Thin wrapper around Gemini. The API key is read from the environment (.env) and never logged."""

import logging
import os

GEMINI_MODEL_NAME = "gemini-3.5-flash-lite"
logger = logging.getLogger("musicrag")


class LLMUnavailable(Exception):
    """Raised when there is no API key or the Gemini call fails."""


class GeminiClient:
    """Sends one prompt to Gemini and returns the text of the reply."""

    def __init__(self):
        try:
            from dotenv import load_dotenv
            load_dotenv()
        except ImportError:
            pass
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise LLMUnavailable("GEMINI_API_KEY is not set. Put it in a .env file (see README).")
        from google import genai
        self._client = genai.Client(api_key=api_key)

    def ask(self, prompt: str) -> str:
        """Return Gemini's text reply, or raise LLMUnavailable if the call fails."""
        try:
            response = self._client.models.generate_content(model=GEMINI_MODEL_NAME, contents=prompt)
            return (response.text or "").strip()
        except Exception as exc:  # network, quota, bad key, etc.
            logger.error("Gemini call failed: %s", type(exc).__name__)
            raise LLMUnavailable(f"Gemini call failed ({type(exc).__name__}).") from exc
