"""
tools/translation_tool.py  [CUSTOM TOOL 1]
------------------------------------------
Translates text between languages using the free MyMemory translation API.

No API key is required for low-volume usage (up to 5,000 words/day per IP).
Reference: https://mymemory.translated.net/doc/spec.php
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import requests

from base_tool import BaseTool

_MYMEMORY_URL = "https://api.mymemory.translated.net/get"
_TIMEOUT_SECS = 10

# Common language codes for the LLM's reference
_LANGUAGE_HINTS = (
    "af, sq, ar, hy, az, eu, be, bn, bs, bg, ca, zh, hr, cs, da, nl, "
    "en, et, fi, fr, gl, ka, de, el, gu, ht, he, hi, hu, is, id, ga, "
    "it, ja, kn, kk, ko, lv, lt, mk, ms, ml, mt, mi, mr, mn, ne, no, "
    "fa, pl, pt, pa, ro, ru, sr, sk, sl, es, sw, sv, tl, ta, te, th, "
    "tr, uk, ur, vi, cy, xh, yi, zu"
)


class TranslationTool(BaseTool):
    """
    CUSTOM TOOL – translates text between any two languages.

    Uses the MyMemory public API which is free and does not require an API key.
    Language codes follow ISO 639-1 (e.g. 'en', 'fr', 'de', 'ja', 'zh').
    """

    @property
    def name(self) -> str:
        return "translate_text"

    @property
    def description(self) -> str:
        return (
            "Translates a piece of text from one language to another. "
            "Language codes must be ISO 639-1 two-letter codes, e.g. 'en' for English, "
            "'fr' for French, 'de' for German, 'ja' for Japanese, 'zh' for Chinese. "
            "If the source language is unknown, pass 'auto' to detect it automatically."
        )

    def execute(
        self,
        text: str,
        target_language: str,
        source_language: Optional[str] = "auto",
    ) -> str:
        """
        Args:
            text:            The text to translate (max ~500 characters per call).
            target_language: ISO 639-1 code of the desired output language, e.g. 'es'.
            source_language: ISO 639-1 code of the input language. Use 'auto' to
                             detect automatically (default).

        Returns:
            The translated text, along with match-quality metadata.
        """
        if not text.strip():
            return "Error: No text provided for translation."

        src  = (source_language or "auto").strip().lower()
        tgt  = target_language.strip().lower()

        # MyMemory uses "en|fr" pairs; "auto" is not a valid source code so we
        # omit the source side, letting the service detect it.
        if src == "auto":
            langpair = f"|{tgt}"
        else:
            langpair = f"{src}|{tgt}"

        params = {"q": text, "langpair": langpair}

        try:
            response = requests.get(_MYMEMORY_URL, params=params, timeout=_TIMEOUT_SECS)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.ConnectionError:
            return "Error: Could not connect to the translation service."
        except requests.exceptions.Timeout:
            return "Error: Translation service timed out."
        except requests.exceptions.HTTPError as exc:
            return f"Error: Translation service returned HTTP {exc.response.status_code}."
        except ValueError:
            return "Error: Could not parse the translation service response."

        response_status = data.get("responseStatus", 0)
        if response_status != 200:
            detail = data.get("responseDetails", "Unknown error from translation service.")
            return f"Error: {detail}"

        translated = data["responseData"]["translatedText"]
        quality    = data["responseData"].get("match", 0.0)

        # MyMemory sometimes returns ALL-CAPS error strings as "translated" text
        if translated.upper() == translated and len(translated) > 20:
            return f"Error: Translation service could not handle this request. Try a shorter text."

        lang_label = f"{src.upper()} → {tgt.upper()}" if src != "auto" else f"auto → {tgt.upper()}"
        quality_pct = int(float(quality) * 100)

        return (
            f"Translation ({lang_label}):\n"
            f"  Original:   {text}\n"
            f"  Translated: {translated}\n"
            f"  Confidence: {quality_pct}%"
        )

    def get_declaration(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "The text to translate.",
                    },
                    "target_language": {
                        "type": "string",
                        "description": (
                            f"ISO 639-1 language code for the output language. "
                            f"Examples: {_LANGUAGE_HINTS[:80]}…"
                        ),
                    },
                    "source_language": {
                        "type": "string",
                        "description": (
                            "ISO 639-1 code for the input language. "
                            "Use 'auto' or omit to auto-detect."
                        ),
                    },
                },
                "required": ["text", "target_language"],
            },
        }
