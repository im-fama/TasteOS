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
    "african",
    "american",
    "caribbean",
    "chinese",
    "european",
    "french",
    "german",
    "greek",
    "indian",
    "italian",
    "japanese",
    "korean",
    "mediterranean",
    "mexican",
    "middle-eastern",
    "south-american",
    "spanish",
    "thai",
    "vietnamese",
)

# Food.com / data-v1 cuisine values that map onto the vocabulary above.
CUISINE_ALIASES: dict[str, str] = {
    "southern-united-states": "american",
    "northeastern-united-states": "american",
    "midwestern": "american",
    "tex-mex": "mexican",
    "pakistani": "indian",
    "moroccan": "african",
    "ethiopian": "african",
    "egyptian": "african",
    "lebanese": "middle-eastern",
    "turkish": "middle-eastern",
    "iranian-persian": "middle-eastern",
    "brazilian": "south-american",
    "peruvian": "south-american",
    "argentine": "south-american",
    "cuban": "caribbean",
    "jamaican": "caribbean",
    "puerto-rican": "caribbean",
    "british-columbian": "american",
    "english": "european",
    "irish": "european",
    "scottish": "european",
    "scandinavian": "european",
    "dutch": "european",
    "polish": "european",
    "russian": "european",
    "hungarian": "european",
    "portuguese": "european",
    "swiss": "european",
    "austrian": "european",
    "belgian": "european",
    "korean": "korean",
    "asian": "",
}

# Ingredients everyone is assumed to have; never reported as "missing".
STAPLES: frozenset[str] = frozenset({"salt", "black pepper", "water"})
