"""Controlled vocabularies shared by the API contract, the frontend and the mocks.

Changing any of these is a contract change: open a PR touching contracts/ too.
Diet / allergen ids must match the tags A's tagger writes into the processed data.
"""

from typing import Literal, get_args

Diet = Literal["vegan", "vegetarian", "pescatarian", "gluten-free", "dairy-free", "halal"]
Allergen = Literal[
    "gluten", "dairy", "egg", "peanut", "tree-nut", "soy", "fish", "shellfish", "sesame"
]
EventType = Literal["rating", "cooked", "skip", "click", "modify", "save", "unsave"]

DIETS: tuple[str, ...] = get_args(Diet)
ALLERGENS: tuple[str, ...] = get_args(Allergen)
EVENT_TYPES: tuple[str, ...] = get_args(EventType)

CUISINES: tuple[str, ...] = (
    "american",
    "chinese",
    "french",
    "greek",
    "indian",
    "italian",
    "japanese",
    "korean",
    "mediterranean",
    "mexican",
    "middle-eastern",
    "thai",
)

# Ingredients everyone is assumed to have; never reported as "missing".
STAPLES: frozenset[str] = frozenset({"salt", "black pepper", "water"})
