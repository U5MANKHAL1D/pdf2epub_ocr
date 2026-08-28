from typing import List

from spellchecker import SpellChecker

from . import config


class SpellCheckerService:
    """
    Wrapper around pyspellchecker.
    """

    def __init__(self, language: str = None):
        self.enabled = True
        language = language or config.SPELLCHECK_LANGUAGE

        try:
            self.spell = SpellChecker(language=language)
        except Exception:
            self.spell = None
            self.enabled = False

    def known(self, word: str) -> bool:
        if not self.enabled or not word:
            return True

        return word.lower() in self.spell

    def suggest(self, word: str) -> List[str]:
        if not self.enabled or not word:
            return []

        candidates = self.spell.candidates(word.lower())

        if not candidates:
            return []

        return sorted(candidates)