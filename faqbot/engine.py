"""TF-IDF retrieval over a small FAQ file. Pure Python, no model download."""

import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .text import features, normalize, tokenize

MIN_CONFIDENCE = 0.30  # below this the bot says it does not know
KEYWORD_BONUS = 0.25  # below MIN_CONFIDENCE, so a keyword alone never answers
BANGLA_ENDINGS = ("ে", "ের", "টা", "টার", "টি", "টির", "কে", "তে", "র", "ও", "ই")
SUGGESTION_COUNT = 3


@dataclass(frozen=True)
class Reply:
    text: str
    faq_id: str | None
    confidence: float
    suggestions: tuple[str, ...] = ()


@dataclass(frozen=True)
class Faq:
    id: str
    questions: tuple[str, ...]
    answer: str
    keywords: tuple[str, ...] = ()


def load_faqs(path: Path) -> tuple[dict, list[Faq]]:
    """Read and validate the FAQ file. Raises ValueError with a clear reason."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("The FAQ file must be an object with a 'faqs' list")
    faqs = []
    for index, item in enumerate(data.get("faqs", [])):
        if not isinstance(item, dict) or not (item.get("id") and item.get("questions") and item.get("answer")):
            raise ValueError(f"FAQ #{index + 1} needs id, questions and answer")
        if not isinstance(item["questions"], list) or not isinstance(item.get("keywords", []), list):
            raise ValueError(f"FAQ '{item['id']}': questions and keywords must be lists")
        keywords = tuple(normalize(word) for word in item.get("keywords", []))
        if not all(keywords):
            raise ValueError(f"FAQ '{item['id']}' has an empty keyword")
        faqs.append(Faq(item["id"], tuple(item["questions"]), item["answer"], keywords))
    if not faqs:
        raise ValueError(f"No FAQs found in {path}")
    if len({faq.id for faq in faqs}) != len(faqs):
        raise ValueError("FAQ ids must be unique")
    return data, faqs


def has_keyword(words: list[str], keywords: tuple[str, ...]) -> bool:
    """Match whole words, allowing Bangla endings (ফেরত, ফেরতের) but not ছাড় in ছাড়া."""
    allowed = {keyword + ending for keyword in keywords for ending in ("", *BANGLA_ENDINGS)}
    return not allowed.isdisjoint(words)


class FaqBot:
    def __init__(self, faqs: list[Faq], fallback: str):
        self._faqs = faqs
        self._fallback = fallback
        rows = [(faq, features(question)) for faq in faqs for question in faq.questions]
        document_count = Counter(name for _, found in rows for name in set(found))
        self._idf = {
            name: math.log((1 + len(rows)) / (1 + count)) + 1
            for name, count in document_count.items()
        }
        self._unseen_idf = math.log(1 + len(rows)) + 1
        self._vectors = [(faq, self._vector(found)) for faq, found in rows]

    @classmethod
    def from_file(cls, path: Path) -> "FaqBot":
        data, faqs = load_faqs(path)
        return cls(faqs, data.get("fallback", "দুঃখিত, এই প্রশ্নের উত্তর আমার জানা নেই।"))

    def _vector(self, found: list[str]) -> dict[str, float]:
        # Unknown features stay in the length, so off-topic words lower the score.
        weights = {
            name: (1 + math.log(count)) * self._idf.get(name, self._unseen_idf)
            for name, count in Counter(found).items()
        }
        length = math.sqrt(sum(value * value for value in weights.values()))
        return {name: value / length for name, value in weights.items()} if length else {}

    def rank(self, question: str) -> list[tuple[Faq, float]]:
        """Every FAQ with its best-matching question score, best first."""
        query = self._vector(features(question))
        best = {faq.id: 0.0 for faq in self._faqs}
        for faq, vector in self._vectors:
            score = sum(value * vector.get(name, 0.0) for name, value in query.items())
            best[faq.id] = max(best[faq.id], score)
        words = tokenize(question)
        scored = [
            (faq, min(1.0, best[faq.id] + KEYWORD_BONUS * has_keyword(words, faq.keywords)))
            for faq in self._faqs
        ]
        return sorted(scored, key=lambda pair: -pair[1])

    def ask(self, question: str) -> Reply:
        ranked = self.rank(question)
        top, score = ranked[0]
        if score >= MIN_CONFIDENCE:
            return Reply(top.answer, top.id, score)
        suggestions = tuple(faq.questions[0] for faq, _ in ranked[:SUGGESTION_COUNT])
        return Reply(self._fallback, None, score, suggestions)
