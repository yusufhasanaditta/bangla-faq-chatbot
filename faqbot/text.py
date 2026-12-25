"""Bangla-aware text cleaning and feature extraction."""

import re
import unicodedata

_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_ZERO_WIDTH = re.compile("[\u200b-\u200d\ufeff]")
# Keep Bangla letters, vowel signs and hasanta. The danda (।) becomes a space.
_NOT_WORD = re.compile(r"[^\u0980-\u09ffa-z0-9]+")

# Words that appear in almost any question. Negators (না, নেই, nai) are kept.
STOP_WORDS = frozenset(
    unicodedata.normalize("NFC", word)
    for word in (
        "আমি আমার আমাকে আপনি আপনার আপনাদের আপনারা কি কী কে এর এবং ও এই যে তা হয় "
        "হবে আছে করে করা করব করবো করতে জন্য থেকে একটা একটু ভাই আপু প্লিজ "
        "চাই যাবে কোথায় কীভাবে কিভাবে "
        "ami amar amake apni apnar apnader ki er ebong ei je hoy hobe ache kore kora "
        "chai jabe kothay kivabe kibhabe "
        "korbo korte jonno theke ekta ektu bhai vai apu please "
        "i my me you your the a an is are do does can to of for it"
    ).split()
)

# Bangla consonants mapped to the Latin letter people type in Banglish.
_BANGLA_SOUND = {
    "ক": "k", "খ": "k", "গ": "g", "ঘ": "g", "ঙ": "n", "চ": "c", "ছ": "c",
    "জ": "j", "ঝ": "j", "ঞ": "n", "ট": "t", "ঠ": "t", "ড": "d", "ঢ": "d",
    "ণ": "n", "ত": "t", "থ": "t", "দ": "d", "ধ": "d", "ন": "n", "প": "p",
    "ফ": "f", "ব": "b", "ভ": "b", "ম": "m", "য": "j", "র": "r", "ল": "l",
    "শ": "s", "ষ": "s", "স": "s", "হ": "h", "ৎ": "t", "ং": "n",
}
# Order matters: multi-letter sounds are replaced before single letters.
_LATIN_SOUND = (
    ("chh", "c"), ("ch", "c"), ("sh", "s"), ("kh", "k"), ("gh", "g"), ("jh", "j"),
    ("th", "t"), ("dh", "d"), ("ph", "f"), ("bh", "b"), ("ck", "k"), ("ng", "n"),
    ("v", "b"), ("z", "j"), ("q", "k"), ("x", "ks"), ("w", ""), ("y", ""),
)
_NUKTA = "\u09bc"


def normalize(text: str) -> str:
    """Return lower-case NFC text with ASCII digits and single spaces."""
    text = _ZERO_WIDTH.sub("", unicodedata.normalize("NFC", text))
    text = text.lower().translate(_DIGITS)
    return " ".join(_NOT_WORD.sub(" ", text).split())


def tokenize(text: str) -> list[str]:
    return [word for word in normalize(text).split() if word not in STOP_WORDS]


def sound_key(word: str) -> str:
    """Consonant skeleton shared by a Bangla word and its Banglish spelling.

    ডেলিভারি, delivery and delibhari all become "dlbr".
    """
    if re.search(r"[\u0980-\u09ff]", word):
        word = word.replace("য" + _NUKTA, "")  # য় is a glide, like Latin y
        key = "".join(_BANGLA_SOUND.get(char, "") for char in word)
    else:
        for source, target in _LATIN_SOUND:
            word = word.replace(source, target)
        key = re.sub(r"[aeiou0-9]", "", word)
    return re.sub(r"(.)\1+", r"\1", key)


def features(text: str) -> list[str]:
    """Words, character n-grams (typos, suffixes) and sound keys (Banglish)."""
    found: list[str] = []
    for word in tokenize(text):
        padded = f"<{word}>"
        grams = [
            f"g:{padded[i:i + size]}"
            for size in (3, 4)
            for i in range(len(padded) - size + 1)
        ]
        key = sound_key(word)
        # One-consonant keys match too many unrelated words.
        sounds = [f"s:{key}"] * 3 if len(key) >= 2 else []
        found += [f"w:{word}"] * 2 + grams + sounds
    return found
