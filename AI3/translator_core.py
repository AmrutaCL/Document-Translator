import os
from dataclasses import dataclass
from typing import Optional

import langid
from langdetect import detect, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException
from langcodes import Language
from ollama import Client
import pycountry


DetectorFactory.seed = 0


@dataclass
class TranslationResult:
    translated_text: str
    source_language_code: str
    source_language_name: str
    target_language_code: str
    target_language_name: str


class LLMTranslator:
    def __init__(self, model: str = "llama3.1:8b", host: Optional[str] = None):
        self.model = model
        self.host = host or os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.client = Client(host=self.host)

        try:
            self.client.list()
        except Exception as ex:
            raise ValueError(
                f"Could not connect to Ollama at {self.host}. Make sure Ollama is running. Details: {ex}"
            ) from ex

    @staticmethod
    def language_name(language_code: str) -> str:
        if not language_code:
            return "Unknown"
        if language_code == "unknown":
            return "Unknown"

        normalized = language_code.strip().lower()
        base_code = normalized.split("-")[0]

        # Friendly names for common codes used in this app.
        common = {
            "en": "English",
            "de": "German",
            "fr": "French",
            "es": "Spanish",
            "hi": "Hindi",
            "ja": "Japanese",
            "zh": "Chinese",
            "ar": "Arabic",
            "pt": "Portuguese",
            "ta": "Tamil",
            "no": "Norwegian",
        }
        if normalized in common:
            return common[normalized]
        if base_code in common:
            return common[base_code]

        # pycountry gives reliable ISO language labels when available.
        try:
            by_alpha2 = pycountry.languages.get(alpha_2=base_code)
            if by_alpha2 and hasattr(by_alpha2, "name"):
                return by_alpha2.name
        except Exception:
            pass

        try:
            by_alpha3 = pycountry.languages.get(alpha_3=base_code)
            if by_alpha3 and hasattr(by_alpha3, "name"):
                return by_alpha3.name
        except Exception:
            pass

        try:
            return Language.get(language_code).display_name("en")
        except Exception:
            return language_code

    @staticmethod
    def detect_language(text: str) -> str:
        clean_text = (text or "").strip()
        if not clean_text:
            return "unknown"

        # langid tends to be more stable on short phrases such as "guten morgen".
        try:
            langid_code, _score = langid.classify(clean_text)
            if langid_code:
                return langid_code
        except Exception:
            pass

        # Fallback to langdetect for compatibility if langid fails.
        try:
            return detect(clean_text)
        except LangDetectException:
            return "unknown"

    def translate_text(self, text: str, target_language_code: str, source_language_code: Optional[str] = None) -> TranslationResult:
        if not text or not text.strip():
            return TranslationResult(
                translated_text="",
                source_language_code="unknown",
                source_language_name="Unknown",
                target_language_code=target_language_code,
                target_language_name=self.language_name(target_language_code),
            )

        source_code = source_language_code or self.detect_language(text)
        if source_code == target_language_code:
            return TranslationResult(
                translated_text=text,
                source_language_code=source_code,
                source_language_name=self.language_name(source_code),
                target_language_code=target_language_code,
                target_language_name=self.language_name(target_language_code),
            )

        system_prompt = (
            "You are a professional translator. Translate faithfully and naturally while preserving "
            "line breaks, bullet structure, numbering, and placeholders. "
            "Return only the translated text with no commentary."
        )

        user_prompt = (
            f"Source language code: {source_code}\n"
            f"Target language code: {target_language_code}\n"
            "Translate this content:\n"
            f"{text}"
        )

        completion = self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            options={"temperature": 0.2},
        )

        translated = completion.get("message", {}).get("content", "")

        return TranslationResult(
            translated_text=translated.strip(),
            source_language_code=source_code,
            source_language_name=self.language_name(source_code),
            target_language_code=target_language_code,
            target_language_name=self.language_name(target_language_code),
        )
