"""Minimal ingredient knowledge base used ONLY by the app's mocks.

* ``categories_of`` / ``tag_ingredients`` stand in for A's dietary/allergen tagger.
* ``find_swap`` stands in for C's substitution knowledge base.

The real versions live in data/ (A) and genai/ (C). Once those exist, the app
should use the tags that come with the processed catalogue and C's modify().
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache

from ..vocab import ALLERGENS, DIETS

# Category ids. Allergen ids are re-used as category ids on purpose.
MEAT, POULTRY, PORK, FISH, SHELLFISH = "meat", "poultry", "pork", "fish", "shellfish"
DAIRY, EGG, GLUTEN, PEANUT, TREE_NUT = "dairy", "egg", "gluten", "peanut", "tree-nut"
SOY, SESAME, HONEY, ALCOHOL = "soy", "sesame", "honey", "alcohol"

DIET_FORBIDS: dict[str, frozenset[str]] = {
    "vegan": frozenset({MEAT, POULTRY, PORK, FISH, SHELLFISH, DAIRY, EGG, HONEY}),
    "vegetarian": frozenset({MEAT, POULTRY, PORK, FISH, SHELLFISH}),
    "pescatarian": frozenset({MEAT, POULTRY, PORK}),
    "gluten-free": frozenset({GLUTEN}),
    "dairy-free": frozenset({DAIRY}),
    "halal": frozenset({PORK, ALCOHOL}),
}
assert set(DIET_FORBIDS) == set(DIETS)

# Exact matches win over keywords (handles "coconut milk", "eggplant", ...).
EXACT: dict[str, frozenset[str]] = {
    "coconut milk": frozenset(),
    "coconut cream": frozenset(),
    "coconut yogurt": frozenset(),
    "coconut aminos": frozenset(),
    "almond milk": frozenset({TREE_NUT}),
    "soy milk": frozenset({SOY}),
    "oat milk": frozenset(),
    "rice milk": frozenset(),
    "peanut butter": frozenset({PEANUT}),
    "sunflower seed butter": frozenset(),
    "butternut squash": frozenset(),
    "eggplant": frozenset(),
    "flax egg": frozenset(),
    "nutritional yeast": frozenset(),
    "rice noodles": frozenset(),
    "corn tortillas": frozenset(),
    "soy sauce": frozenset({SOY, GLUTEN}),
    "tamari": frozenset({SOY}),
    "fish sauce": frozenset({FISH}),
    "worcestershire sauce": frozenset({FISH}),
    "gochujang": frozenset({SOY, GLUTEN}),
    "miso paste": frozenset({SOY}),
    "chocolate chips": frozenset({DAIRY}),
    "green curry paste": frozenset({SHELLFISH}),
    "cream of tartar": frozenset(),
    "smoked tempeh": frozenset({SOY}),
    "marinated tofu": frozenset({SOY}),
    "rice vinegar": frozenset(),
    "white wine vinegar": frozenset(),
    "zucchini noodles": frozenset(),
    "chickpea miso": frozenset(),
    "dairy-free chocolate chips": frozenset(),
    "vegetable stock": frozenset(),
    "beef stock": frozenset({MEAT}),
    "chicken stock": frozenset({POULTRY}),
    # words that look like meat but are not
    "celery rib": frozenset(),
    "celery ribs": frozenset(),
    "goat cheese": frozenset({DAIRY}),
    "goat milk": frozenset({DAIRY}),
    "mincemeat": frozenset(),
    "coconut meat": frozenset(),
    "nutmeg": frozenset(),
    "eggplants": frozenset(),
    "hamburger bun": frozenset({GLUTEN}),
    "hamburger buns": frozenset({GLUTEN}),
}

KEYWORDS: dict[str, frozenset[str]] = {
    **{
        k: frozenset({MEAT})
        for k in (
            "beef",
            "steak",
            "lamb",
            "veal",
            "venison",
            "chuck",
            "elk",
            "bison",
            "buffalo",
            "moose",
            "boar",
            "rabbit",
            "goat",
            "mutton",
            "brisket",
            "sirloin",
            "tenderloin",
            "ribeye",
            "rib eye",
            "ribs",
            "short rib",
            "oxtail",
            "meat",
            "meatball",
            "meatloaf",
            "corned",
            "pastrami",
            "jerky",
            "liver",
            "kidney",
            "tripe",
            "gelatin",
            "gelatine",
            "suet",
            "roast beef",
            "pot roast",
            "hamburger",
            "burger patty",
            "bone broth",
            "beef broth",
        )
    },
    **{
        k: frozenset({POULTRY})
        for k in ("chicken", "turkey", "duck", "goose", "hen", "quail", "pheasant", "poultry")
    },
    **{
        k: frozenset({PORK})
        for k in (
            "pork",
            "bacon",
            "ham",
            "pancetta",
            "sausage",
            "chorizo",
            "prosciutto",
            "salami",
            "pepperoni",
            "kielbasa",
            "bratwurst",
            "hot dog",
            "frankfurter",
            "lard",
            "lardons",
            "guanciale",
            "spareribs",
        )
    },
    **{
        k: frozenset({FISH})
        for k in (
            "fish",
            "salmon",
            "tuna",
            "cod",
            "anchovy",
            "anchovies",
            "sardine",
            "tilapia",
            "mackerel",
            "trout",
            "halibut",
            "haddock",
            "snapper",
            "catfish",
            "swordfish",
            "mahi",
            "herring",
            "flounder",
            "pollock",
            "sea bass",
            "bonito",
            "caviar",
            "roe",
        )
    },
    **{
        k: frozenset({SHELLFISH})
        for k in (
            "shrimp",
            "prawn",
            "crab",
            "lobster",
            "mussel",
            "clam",
            "scallop",
            "oyster",
            "squid",
            "calamari",
            "octopus",
            "crawfish",
            "crayfish",
            "langoustine",
        )
    },
    **{
        k: frozenset({DAIRY})
        for k in (
            "milk",
            "butter",
            "cream",
            "cheese",
            "yogurt",
            "parmesan",
            "mozzarella",
            "feta",
            "cheddar",
            "gruyere",
            "ghee",
            "ricotta",
            "paneer",
            "buttermilk",
            "whey",
            "custard",
        )
    },
    **{k: frozenset({EGG}) for k in ("egg", "mayonnaise", "meringue")},
    **{
        k: frozenset({GLUTEN})
        for k in (
            "flour",
            "bread",
            "pasta",
            "spaghetti",
            "penne",
            "noodle",
            "tortilla",
            "couscous",
            "breadcrumb",
            "pita",
            "dough",
            "barley",
            "croutons",
            "biscuit",
            "cracker",
            "bulgur",
            "semolina",
            "rye",
            "wheat",
        )
    },
    **{k: frozenset({PEANUT}) for k in ("peanut",)},
    **{
        k: frozenset({TREE_NUT})
        for k in (
            "almond",
            "cashew",
            "walnut",
            "pecan",
            "pistachio",
            "hazelnut",
            "pine nut",
            "macadamia",
        )
    },
    **{k: frozenset({SOY}) for k in ("tofu", "soy", "edamame", "tempeh", "miso")},
    **{k: frozenset({SESAME}) for k in ("sesame", "tahini")},
    **{k: frozenset({HONEY}) for k in ("honey",)},
    **{
        k: frozenset({ALCOHOL})
        for k in (
            "wine",
            "beer",
            "mirin",
            "rum",
            "brandy",
            "sake",
            "vodka",
            "tequila",
            "whiskey",
            "bourbon",
            "liqueur",
            "sherry",
        )
    },
}
# Packaged / processed ingredients common in Food.com recipes.
KEYWORDS.update(
    {
        # gelatin is usually pork-derived: not vegan, vegetarian or halal
        **{k: frozenset({PORK}) for k in ("gelatin", "gelatine", "marshmallow", "jello", "jell-o")},
        **{
            k: frozenset({DAIRY})
            for k in (
                "mascarpone",
                "pudding",
                "whipped topping",
                "cool whip",
                "half-and-half",
                "brie",
                "gouda",
                "provolone",
                "pecorino",
                "romano",
                "queso",
                "casein",
                "creme fraiche",
            )
        },
        **{
            k: frozenset({GLUTEN})
            for k in (
                "wafer",
                "graham",
                "cookie",
                "cake mix",
                "pretzel",
                "phyllo",
                "pastry",
                "stuffing",
                "crouton",
                "panko",
            )
        },
        "ladyfinger": frozenset({GLUTEN, EGG}),
    }
)
ANIMAL = frozenset({MEAT, POULTRY, PORK, FISH, SHELLFISH})
_KEYWORD_RE = [(re.compile(rf"\b{re.escape(k)}(s|es)?\b"), cats) for k, cats in KEYWORDS.items()]


def normalise(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


@lru_cache(maxsize=65536)
def categories_of(ingredient: str) -> frozenset[str]:
    name = normalise(ingredient)
    if name in EXACT:
        return EXACT[name]
    if name.startswith("vegan "):
        return frozenset()
    if name.startswith("gluten-free "):
        return categories_of(name.removeprefix("gluten-free ")) - {GLUTEN}
    cats: set[str] = set()
    for rx, c in _KEYWORD_RE:
        if rx.search(name):
            cats |= c
    return frozenset(cats)


def tag_ingredients(ingredients: Iterable[str], name: str = "") -> tuple[list[str], list[str]]:
    """Return (diet_tags, allergens) for a list of normalised ingredient names.

    The recipe name is also scanned for animal products ("... sauce for chicken"): conservative
    on purpose, a diet tag is a safety promise.
    """
    cats: set[str] = set()
    for ing in ingredients:
        cats |= categories_of(ing)
    if name:
        n = re.sub(r"(goat cheese|celery ribs?|mincemeat|coconut meat)", "", normalise(name))
        cats |= categories_of(n) & ANIMAL
    diets = [d for d in DIETS if not (DIET_FORBIDS[d] & cats)]
    allergens = [a for a in ALLERGENS if a in cats]
    return diets, allergens


def forbidden_categories(diets: Iterable[str], allergies: Iterable[str]) -> frozenset[str]:
    out: set[str] = set()
    for d in diets:
        out |= DIET_FORBIDS.get(d, frozenset())
    out |= set(allergies)
    return frozenset(out)


# --- Substitutions (stand-in for C's knowledge base) -------------------------

SWAPS: dict[str, list[str]] = {
    # protein
    "chicken breast": ["firm tofu", "chickpeas"],
    "chicken thighs": ["firm tofu", "chickpeas"],
    "ground beef": ["lentils", "mushrooms"],
    "ground lamb": ["lentils", "mushrooms"],
    "steak": ["portobello mushrooms"],
    "bacon": ["smoked tempeh", "smoked paprika mushrooms"],
    "shrimp": ["chickpeas", "king oyster mushrooms"],
    "salmon": ["firm tofu", "chickpeas"],
    "cod": ["firm tofu", "cauliflower"],
    "anchovy": ["capers"],
    "fish sauce": ["tamari", "soy sauce", "coconut aminos"],
    "beef stock": ["vegetable stock"],
    "chicken stock": ["vegetable stock"],
    # dairy / egg
    "butter": ["vegan butter", "olive oil"],
    "milk": ["soy milk", "rice milk"],
    "heavy cream": ["coconut cream"],
    "sour cream": ["coconut yogurt"],
    "yogurt": ["coconut yogurt"],
    "parmesan": ["nutritional yeast"],
    "mozzarella": ["vegan cheese"],
    "cheddar": ["vegan cheese"],
    "gruyere": ["vegan cheese"],
    "feta": ["vegan feta", "marinated tofu"],
    "egg": ["flax egg"],
    "chocolate chips": ["dairy-free chocolate chips"],
    # gluten
    "flour": ["gluten-free flour blend"],
    "spaghetti": ["gluten-free spaghetti", "zucchini noodles"],
    "pasta": ["gluten-free pasta"],
    "bread": ["gluten-free bread"],
    "pita bread": ["gluten-free flatbread"],
    "pizza dough": ["gluten-free pizza dough"],
    "tortillas": ["corn tortillas"],
    "soy sauce": ["tamari", "coconut aminos"],
    "gochujang": ["chili paste", "sriracha"],
    "couscous": ["quinoa"],
    # nuts / seeds
    "peanuts": ["roasted sunflower seeds"],
    "peanut butter": ["sunflower seed butter"],
    "almond milk": ["oat milk", "rice milk"],
    "cashews": ["sunflower seeds", "pumpkin seeds"],
    "pine nuts": ["sunflower seeds", "pumpkin seeds"],
    "tahini": ["sunflower seed butter"],
    "sesame oil": ["olive oil"],
    "sesame seeds": ["pumpkin seeds"],
    # soy
    "firm tofu": ["chickpeas"],
    "miso paste": ["chickpea miso", "salt"],
    "tamari": ["coconut aminos"],
    # misc
    "honey": ["maple syrup"],
    "white wine": ["vegetable stock"],
    "red wine": ["vegetable stock"],
    "mirin": ["rice vinegar"],
    "green curry paste": ["vegan green curry paste"],
    # "I don't have it" swaps for common items
    "onion": ["shallot", "leek"],
    "red onion": ["shallot", "onion"],
    "garlic": ["garlic powder"],
    "lemon": ["lime", "white wine vinegar"],
    "lime": ["lemon"],
    "cilantro": ["parsley"],
    "basil": ["parsley", "spinach"],
    "spinach": ["kale"],
    "kale": ["spinach"],
    "rice": ["quinoa", "couscous"],
    "potato": ["sweet potato"],
    "sweet potato": ["potato", "butternut squash"],
    "bell pepper": ["zucchini"],
    "tomato": ["canned tomatoes"],
    "chickpeas": ["white beans"],
    "black beans": ["kidney beans"],
    "kidney beans": ["black beans"],
    "lentils": ["chickpeas"],
    "broccoli": ["green beans"],
    "mushrooms": ["eggplant"],
    "coconut milk": ["coconut cream", "soy milk"],
    "olive oil": ["vegetable oil"],
    "vegetable oil": ["olive oil"],
    "brown sugar": ["sugar", "maple syrup"],
    "maple syrup": ["brown sugar"],
}


def find_swap(ingredient: str, forbidden: frozenset[str], avoid: Iterable[str] = ()) -> str | None:
    """First substitute that is not forbidden and not something the user lacks."""
    avoid_set = {normalise(a) for a in avoid}
    for cand in SWAPS.get(normalise(ingredient), []):
        if cand in avoid_set:
            continue
        if categories_of(cand) & forbidden:
            continue
        return cand
    return None
