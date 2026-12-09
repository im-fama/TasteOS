"""Ingredient normalisation and unit parsing. Owner: A.

    parse_ingredient("2 1/2 cups finely chopped onions")
      -> Parsed(quantity=2.5, unit='cup', name='onion', raw='2 1/2 cups ...')
    normalize_ingredient("1 tsp haldi (turmeric)") -> 'turmeric'

Steps: lower-case, drop bracketed notes, read a leading quantity (2, 1/2,
2 1/2, 1-2, ½) and unit (cup, tbsp, g, ...), strip preparation words
(chopped, fresh, ...), map Urdu/Hindi and spelling aliases to one English name
(dhania -> coriander), then singularise (tomatoes -> tomato).

Used on RecipeNLG-style strings (Indian Food, TheMealDB) and on Food.com
ingredient names (which have no quantities, so only the alias and plural rules
change them).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache

UNITS = {
    "cup": ["cups", "cup", "c"],
    "tbsp": ["tablespoons", "tablespoon", "tbsps", "tbsp", "tbs", "tbl", "t"],
    "tsp": ["teaspoons", "teaspoon", "tsps", "tsp"],
    "g": ["grams", "gram", "gms", "gm", "g"],
    "kg": ["kilograms", "kilogram", "kgs", "kg"],
    "ml": ["millilitres", "milliliters", "ml"],
    "l": ["litres", "liters", "litre", "liter", "l"],
    "oz": ["ounces", "ounce", "oz"],
    "lb": ["pounds", "pound", "lbs", "lb"],
    "pinch": ["pinches", "pinch"],
    "dash": ["dashes", "dash"],
    "clove": ["cloves of", "clove of"],
    "can": ["cans", "can", "tins", "tin"],
    "piece": ["pieces", "piece", "pcs"],
    "slice": ["slices", "slice"],
    "bunch": ["bunches", "bunch"],
    "sprig": ["sprigs", "sprig"],
    "handful": ["handfuls", "handful"],
    "packet": ["packets", "packet", "packages", "package", "pkg"],
    "stick": ["sticks", "stick"],
    "inch": ["inches", "inch"],
}
_UNIT_LOOKUP = {alias: unit for unit, aliases in UNITS.items() for alias in aliases}
_UNIT_RE = "|".join(sorted((re.escape(a) for a in _UNIT_LOOKUP), key=len, reverse=True))

_UNICODE_FRACTIONS = {
    "½": "1/2",
    "⅓": "1/3",
    "⅔": "2/3",
    "¼": "1/4",
    "¾": "3/4",
    "⅛": "1/8",
}
_QTY_RE = re.compile(
    r"^\s*(\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)(?:\s*(?:-|to)\s*(\d+(?:\.\d+)?|\d+/\d+))?\s*"
)
_UNIT_AFTER_QTY = re.compile(rf"^({_UNIT_RE})\.?(?=\s|$)\s*")

PREP_WORDS = {
    "chopped",
    "finely",
    "roughly",
    "coarsely",
    "thinly",
    "thickly",
    "sliced",
    "diced",
    "minced",
    "grated",
    "shredded",
    "crushed",
    "ground",
    "fresh",
    "freshly",
    "large",
    "small",
    "medium",
    "big",
    "whole",
    "peeled",
    "deseeded",
    "seeded",
    "cored",
    "trimmed",
    "boneless",
    "skinless",
    "cooked",
    "uncooked",
    "raw",
    "dried",
    "frozen",
    "thawed",
    "softened",
    "melted",
    "beaten",
    "lightly",
    "packed",
    "heaped",
    "level",
    "rounded",
    "optional",
    "to",
    "taste",
    "as",
    "required",
    "needed",
    "per",
    "for",
    "garnish",
    "garnishing",
    "about",
    "approx",
    "approximately",
    "few",
    "some",
    "of",
    "a",
    "an",
    "the",
    "and",
    "or",
    "cut",
    "into",
    "cubes",
    "cubed",
    "pieces",
    "julienned",
    "halved",
    "quartered",
    "washed",
    "drained",
    "rinsed",
    "soaked",
    "overnight",
    "room",
    "temperature",
    "warm",
    "cold",
    "hot",
    "lukewarm",
    "boiled",
    "roasted",
    "toasted",
    "fine",
    "coarse",
    "extra",
    "plus",
    "more",
    "divided",
    "separated",
    "well",
    "good",
    "quality",
    "pinch",
    "handful",
    "torn",
    "mashed",
    "pureed",
    "squeezed",
    "juiced",
    "zested",
    "inch",
    "piece",
}

# Urdu / Hindi and spelling variants -> one English name (whole-phrase keys).
ALIASES = {
    "dhania": "coriander",
    "dhaniya": "coriander",
    "cilantro": "coriander",
    "coriander leaves": "coriander",
    "hara dhania": "coriander",
    "dhania powder": "coriander powder",
    "jeera": "cumin",
    "zeera": "cumin",
    "cumin seeds": "cumin",
    "haldi": "turmeric",
    "haldi powder": "turmeric",
    "turmeric powder": "turmeric",
    "adrak": "ginger",
    "lehsun": "garlic",
    "lahsun": "garlic",
    "pyaz": "onion",
    "pyaaz": "onion",
    "aloo": "potato",
    "palak": "spinach",
    "namak": "salt",
    "dahi": "yogurt",
    "curd": "yogurt",
    "yoghurt": "yogurt",
    "chawal": "rice",
    "basmati rice": "rice",
    "atta": "whole wheat flour",
    "besan": "chickpea flour",
    "gram flour": "chickpea flour",
    "maida": "all-purpose flour",
    "plain flour": "all-purpose flour",
    "all purpose flour": "all-purpose flour",
    "sooji": "semolina",
    "suji": "semolina",
    "rava": "semolina",
    "methi": "fenugreek",
    "methi leaves": "fenugreek",
    "kasuri methi": "dried fenugreek leaves",
    "elaichi": "cardamom",
    "green cardamom": "cardamom",
    "cardamom pods": "cardamom",
    "dalchini": "cinnamon",
    "laung": "clove",
    "imli": "tamarind",
    "gur": "jaggery",
    "hing": "asafoetida",
    "rai": "mustard seed",
    "sarson": "mustard seed",
    "til": "sesame seed",
    "saunf": "fennel seed",
    "ajwain": "carom seed",
    "kaju": "cashew",
    "badam": "almond",
    "pista": "pistachio",
    "matar": "pea",
    "green peas": "pea",
    "gobi": "cauliflower",
    "phool gobi": "cauliflower",
    "baingan": "eggplant",
    "brinjal": "eggplant",
    "aubergine": "eggplant",
    "bhindi": "okra",
    "ladies finger": "okra",
    "lady finger": "okra",
    "tamatar": "tomato",
    "nimbu": "lemon",
    "lemon juice": "lemon juice",
    "pudina": "mint",
    "mint leaves": "mint",
    "kali mirch": "black pepper",
    "black pepper powder": "black pepper",
    "pepper": "black pepper",
    "lal mirch": "red chili powder",
    "red chilli powder": "red chili powder",
    "chilli powder": "red chili powder",
    "chili powder": "red chili powder",
    "hari mirch": "green chili",
    "green chillies": "green chili",
    "green chilli": "green chili",
    "green chilies": "green chili",
    "rajma": "kidney bean",
    "kabuli chana": "chickpea",
    "chole": "chickpea",
    "garbanzo beans": "chickpea",
    "garbanzo bean": "chickpea",
    "toor dal": "split pigeon pea",
    "arhar dal": "split pigeon pea",
    "moong dal": "split mung bean",
    "masoor dal": "red lentil",
    "urad dal": "split black gram",
    "chana dal": "split chickpea",
    "ghee": "ghee",
    "paneer": "paneer",
    "capsicum": "bell pepper",
    "shimla mirch": "bell pepper",
    "spring onion": "green onion",
    "scallion": "green onion",
    "scallions": "green onion",
    "coriander powder": "coriander powder",
    "garam masala powder": "garam masala",
    "curry leaves": "curry leaf",
    "kadi patta": "curry leaf",
    "sunflower oil": "vegetable oil",
    "refined oil": "vegetable oil",
    "cooking oil": "vegetable oil",
    "oil": "vegetable oil",
    "sugar": "sugar",
    "white sugar": "sugar",
    "granulated sugar": "sugar",
    "caster sugar": "sugar",
    "castor sugar": "sugar",
    "courgette": "zucchini",
    "double cream": "heavy cream",
    "single cream": "light cream",
    "beef mince": "ground beef",
    "minced beef": "ground beef",
    "lamb mince": "ground lamb",
    "minced meat": "ground meat",
    "keema": "ground meat",
    "garlic clove": "garlic",
    "garlic cloves": "garlic",
    "qeema": "ground meat",
    "murgh": "chicken",
    "gosht": "mutton",
}

_IRREGULAR_PLURALS = {
    "leaves": "leaf",
    "loaves": "loaf",
    "halves": "half",
    "knives": "knife",
}
_NO_SINGULAR = {
    "molasses",
    "hummus",
    "couscous",
    "asparagus",
    "swiss",
    "brussels",
    "grits",
    "oats",
    "lentils",
    "peas",
    "greens",
    "noodles",
    "chives",
    "glass",
    "bass",
    "citrus",
    "watercress",
    "series",
    "species",
    "tortilla chips",
    "chips",
    "sprinkles",
    "capers",
    "anchovies",
}


@dataclass
class Parsed:
    quantity: float | None
    unit: str | None
    name: str
    raw: str


def _to_number(text: str) -> float:
    text = text.strip()
    if " " in text:
        whole, frac = text.split()
        return float(int(whole) + Fraction(frac))
    return float(Fraction(text))


def singularize(word: str) -> str:
    if word in _NO_SINGULAR or len(word) <= 3:
        return word
    if word in _IRREGULAR_PLURALS:
        return _IRREGULAR_PLURALS[word]
    for suffix, repl in (
        ("toes", "to"),
        ("ies", "y"),
        ("ches", "ch"),
        ("shes", "sh"),
        ("sses", "ss"),
        ("oes", "o"),
    ):
        if word.endswith(suffix) and len(word) > len(suffix) + 1:
            return word[: -len(suffix)] + repl
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def _alias(name: str) -> str:
    if name in ALIASES:
        return ALIASES[name]
    words = name.split()
    # try the longest alias phrase inside the name, e.g. "kasuri methi"
    for n in range(len(words), 0, -1):
        for i in range(len(words) - n + 1):
            phrase = " ".join(words[i : i + n])
            if phrase in ALIASES and (n > 1 or len(words) == 1):
                return " ".join(words[:i] + [ALIASES[phrase]] + words[i + n :])
    return name


def parse_ingredient(text: str) -> Parsed:
    raw = str(text)
    t = raw.lower()
    for k, v in _UNICODE_FRACTIONS.items():
        t = t.replace(k, f" {v}")
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)  # bracketed notes
    t = t.split(",")[0]  # "onion, finely chopped" -> "onion"
    t = re.sub(r"\s+", " ", t).strip()

    qty = unit = None
    m = _QTY_RE.match(t)
    if m:
        qty = _to_number(m.group(1))
        if m.group(2):  # range "1-2" -> midpoint
            qty = (qty + _to_number(m.group(2))) / 2
        t = t[m.end() :]
        u = _UNIT_AFTER_QTY.match(t)
        c = re.match(
            r"^cloves?\s+(?=[a-z])", t
        )  # "4 cloves garlic" = unit; "6 cloves" alone = the spice
        if u:
            unit = _UNIT_LOOKUP[u.group(1)]
            t = t[u.end() :]
        elif c:
            unit = "clove"
            t = t[c.end() :]
    else:
        u = re.match(rf"^(a|an)\s+({_UNIT_RE})\b\.?\s*", t)
        if u:
            qty, unit = 1.0, _UNIT_LOOKUP[u.group(2)]
            t = t[u.end() :]

    t = re.sub(r"[^a-z\s\-']", " ", t)
    words = [w for w in t.split() if w not in PREP_WORDS]
    name = " ".join(words).strip(" -")
    name = _alias(name)
    if name in ALIASES.values():
        return Parsed(qty, unit, name, raw)
    parts = name.split()
    if parts:
        parts[-1] = singularize(parts[-1])
    name = _alias(" ".join(parts))
    return Parsed(qty, unit, name, raw)


@lru_cache(maxsize=200_000)
def normalize_ingredient(text: str) -> str:
    return parse_ingredient(text).name


def normalize_list(items) -> list[str]:
    """Normalise and de-duplicate, keeping first-seen order; empty results dropped."""
    out, seen = [], set()
    for it in items:
        n = normalize_ingredient(it)
        if n and n not in seen:
            seen.add(n)
            out.append(n)
    return out
