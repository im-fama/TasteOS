"""Rule-based dietary tagger for TasteOS.

Owner: A (Data & Pipeline). Reused by C (GenAI guardrail) and the cleaning step.

Works on ingredient strings as they appear in Food.com ("2 cups whole milk" or
just "whole milk"). The rules are conservative: when in doubt an ingredient is
treated as NOT safe for a diet, because a false "vegan" label is worse than a
missed one.

Public API
----------
tag_ingredient(text)                -> set of categories it contains
tag_recipe(ingredients)             -> dict of diet flags (is_vegan, ..., is_halal)
allergens(ingredients)              -> allergens present (see ALLERGENS)
find_violations(ingredients, diet)  -> list of (ingredient, category) that break a diet
DIETS                               -> supported diet names
"""

from __future__ import annotations

import re
from typing import Iterable

# Each category: (patterns that mean "contains it", phrases that cancel the match).
# Patterns are matched on word boundaries against the lower-cased ingredient.
_RULES: dict[str, tuple[list[str], list[str]]] = {
    "meat": (
        [
            "chicken",
            "beef",
            "pork",
            "bacon",
            "ham",
            "sausages?",
            "turkey",
            "lamb",
            "veal",
            "prosciutto",
            "salami",
            "pepperoni",
            "chorizo",
            "mutton",
            "duck",
            "goose",
            "venison",
            "steaks?",
            "ribs?",
            "meatballs?",
            "hot dogs?",
            "hamburger",
            "ground meat",
            "meat",
            "gelatin",
            "lard",
            "pancetta",
            "bouillon",
            "broth",
            "stock",
            "drippings",
            "kielbasa",
            "bratwurst",
            "giblets",
            "liver",
            "suet",
            "rabbit",
            "quail",
            "bison",
            "brisket",
            "sirloin",
            "tenderloin",
            "pastrami",
            "corned beef",
            "jerky",
        ],
        [
            "vegan",
            "vegetarian",
            "meatless",
            "veggie",
            "vegetable broth",
            "vegetable stock",
            "vegetable bouillon",
            "mushroom broth",
            "soy chorizo",
            "tofu",
            "seitan",
            "hamburger bun",
            "hot dog bun",
            "beefsteak tomato",
            "ribs of celery",
            "celery rib",
            "stock pot",
            "chicken of the woods",
            "meat tenderizer",
            "coconut meat",
            "crab apple",
            "duck sauce",
        ],
    ),
    "fish": (
        [
            "fish",
            "salmon",
            "tuna",
            "cod",
            "tilapia",
            "anchov(?:y|ies)",
            "sardines?",
            "halibut",
            "trout",
            "mahi",
            "worcestershire",
            "caviar",
            "roe",
            "catfish",
            "haddock",
            "snapper",
            "swordfish",
            "mackerel",
            "bonito",
            "dashi",
            "pomfret",
            "rohu",
            "hilsa",
            "surimi",
        ],
        ["vegan", "vegetarian", "imitation", "fish-free", "vegan worcestershire"],
    ),
    "shellfish": (
        [
            "shrimps?",
            "prawns?",
            "crabs?",
            "crabmeat",
            "lobsters?",
            "clams?",
            "mussels?",
            "oysters?",
            "scallops?",
            "squid",
            "calamari",
            "octopus",
            "crawfish",
            "crayfish",
            "langostino",
            "oyster sauce",
        ],
        [
            "vegan",
            "vegetarian",
            "crab apple",
            "imitation",
            "vegetarian oyster sauce",
            "mushroom oyster sauce",
            "oyster mushroom",
            "oyster mushrooms",
            "oyster crackers",
        ],
    ),
    "soy": (
        [
            "soy",
            "soya",
            "soybeans?",
            "tofu",
            "tempeh",
            "edamame",
            "miso",
            "tamari",
            "textured vegetable protein",
            "tvp",
            "teriyaki",
            "hoisin",
        ],
        ["soy-free", "soy free"],
    ),
    "sesame": (
        ["sesame", "tahini", "til", "gomasio", "halva", "halvah", "za'atar", "zaatar"],
        ["sesame-free", "sesame free"],
    ),
    # Ingredients a halal diet excludes. Keyword rules cannot check how meat was
    # slaughtered, so is_halal means "no pork, lard, gelatin or alcohol", nothing more.
    "haram": (
        [
            "pork",
            "bacon",
            "ham",
            "lard",
            "prosciutto",
            "pancetta",
            "pepperoni",
            "salami",
            "chorizo",
            "sausages?",
            "hot dogs?",
            "kielbasa",
            "bratwurst",
            "gelatin",
            "gelatine",
            "wine",
            "beer",
            "rum",
            "vodka",
            "brandy",
            "bourbon",
            "whiskey",
            "whisky",
            "sherry",
            "sake",
            "mirin",
            "liqueur",
            "kirsch",
            "cognac",
            "tequila",
            "gin",
            "ale",
            "lager",
            "champagne",
            "marsala",
            "amaretto",
            "kahlua",
            "grand marnier",
            "triple sec",
            "vermouth",
            "port",
            "schnapps",
            "cointreau",
            "frangelico",
            "baileys",
            "stout",
            "cider",
            "alcohol",
        ],
        [
            "halal",
            "non-alcoholic",
            "nonalcoholic",
            "alcohol-free",
            "turkey bacon",
            "beef bacon",
            "chicken sausage",
            "turkey sausage",
            "beef sausage",
            "lamb sausage",
            "turkey ham",
            "chicken hot dog",
            "beef hot dog",
            "turkey pepperoni",
            "beef pepperoni",
            "ginger ale",
            "wine vinegar",
            "cider vinegar",
            "apple cider vinegar",
            "rice wine vinegar",
            "vanilla extract",
            "hamburger bun",
            "port salut",
            "agar",
            "sparkling cider",
            "hard cider vinegar",
            "apple cider",
            "beef salami",
            "chicken salami",
            "porter house",
        ],
    ),
    "dairy": (
        [
            "milk",
            "butter",
            "cheeses?",
            "cream",
            "yogh?urt",
            "ghee",
            "buttermilk",
            "whey",
            "casein",
            "parmesan",
            "mozzarella",
            "cheddar",
            "ricotta",
            "mascarpone",
            "half-and-half",
            "half and half",
            "paneer",
            "custard",
            "brie",
            "feta",
            "gouda",
            "gruyere",
            "provolone",
            "romano",
            "kefir",
            "creme fraiche",
            "velveeta",
            "monterey jack",
            "colby",
            "swiss",
            "queso",
            "evaporated",
            "condensed",
            "ice cream",
            "alfredo",
        ],
        [
            "coconut milk",
            "coconut cream",
            "almond milk",
            "soy milk",
            "soymilk",
            "oat milk",
            "rice milk",
            "cashew milk",
            "hemp milk",
            "peanut butter",
            "almond butter",
            "cashew butter",
            "apple butter",
            "cocoa butter",
            "sunflower butter",
            "nut butter",
            "cream of tartar",
            "dairy-free",
            "dairy free",
            "non-dairy",
            "nondairy",
            "vegan",
            "butternut",
            "butter beans",
            "butter bean",
            "butterscotch chips",
            "swiss chard",
            "soy cheese",
            "vegan cheese",
            "coconut yogurt",
            "soy yogurt",
            "creamed corn",
            "cream-style corn",
            "cream style corn",
            "milk of magnesia",
            "coconut milk powder",
            "nutritional yeast",
            "buttercup",
            "cream soda",
        ],
    ),
    "egg": (
        [
            "eggs?",
            "egg whites?",
            "egg yolks?",
            "yolks?",
            "mayonnaise",
            "mayo",
            "meringue",
            "egg noodles",
            "eggnog",
            "aioli",
        ],
        [
            "egg replacer",
            "egg substitute free",
            "vegan",
            "eggless",
            "egg-free",
            "egg free",
            "flax egg",
        ],
    ),
    "honey": (["honey"], ["vegan honey", "agave"]),
    "gluten": (
        [
            "flour",
            "wheat",
            "barley",
            "rye",
            "breads?",
            "breadcrumbs?",
            "bread crumbs",
            "pasta",
            "spaghetti",
            "macaroni",
            "noodles?",
            "couscous",
            "semolina",
            "bulgur",
            "farro",
            "spelt",
            "seitan",
            "crackers?",
            "tortillas?",
            "soy sauce",
            "beer",
            "ale",
            "lager",
            "malt",
            "biscuits?",
            "cookies?",
            "cake mix",
            "pie crust",
            "pie shell",
            "puff pastry",
            "phyllo",
            "filo",
            "croutons?",
            "pretzels?",
            "panko",
            "graham",
            "oats?",
            "oatmeal",
            "rolled oats",
            "bisquick",
            "pizza dough",
            "wontons?",
            "lasagna",
            "fettuccine",
            "penne",
            "linguine",
            "orzo",
            "ramen",
            "udon",
            "crumbs",
            "rotini",
            "ziti",
            "tortellini",
            "ravioli",
            "gnocchi",
            "baguette",
            "buns?",
            "rolls?",
            "muffins?",
            "bagels?",
            "pita",
            "naan",
            "croissants?",
            "stuffing",
            "teriyaki",
            "hoisin",
            "roux",
            "dumplings?",
            "batter",
            "brownie mix",
            "matzo",
            "farina",
            "cream of wheat",
            "kamut",
            "triticale",
            "vital wheat gluten",
        ],
        [
            "gluten-free",
            "gluten free",
            "almond flour",
            "coconut flour",
            "rice flour",
            "corn flour",
            "cornflour",
            "chickpea flour",
            "garbanzo flour",
            "gram flour",
            "tapioca flour",
            "potato flour",
            "buckwheat",
            "rice noodles",
            "rice noodle",
            "glass noodles",
            "cellophane noodles",
            "corn tortilla",
            "corn tortillas",
            "tamari",
            "rice cracker",
            "rice crackers",
            "ginger ale",
            "cassava flour",
            "arrowroot",
            "rice paper",
            "sorghum flour",
            "millet flour",
            "teff flour",
            "kelp noodles",
            "shirataki",
            "zucchini noodles",
            "zoodles",
            "spaghetti squash",
        ],
    ),
    "nuts": (
        [
            "almonds?",
            "walnuts?",
            "pecans?",
            "cashews?",
            "pistachios?",
            "hazelnuts?",
            "filberts?",
            "macadamias?",
            "peanuts?",
            "pine nuts?",
            "pignoli",
            "brazil nuts?",
            "nuts?",
            "praline",
            "marzipan",
            "nutella",
            "almond extract",
            "amaretto",
            "frangelico",
            "chestnuts?",
            "pesto",
        ],
        [
            "water chestnut",
            "water chestnuts",
            "nut-free",
            "nut free",
            "nutmeg",
            "butternut",
            "coconut",
            "doughnut",
            "donut",
        ],
    ),
}

_COMPILED: dict[str, tuple[re.Pattern, list[str]]] = {
    cat: (re.compile(r"\b(?:" + "|".join(pats) + r")\b"), excs)
    for cat, (pats, excs) in _RULES.items()
}

# Diet -> categories that are not allowed.
DIETS: dict[str, set[str]] = {
    "vegetarian": {"meat", "fish", "shellfish"},
    "pescatarian": {"meat"},
    "vegan": {"meat", "fish", "shellfish", "dairy", "egg", "honey"},
    "halal": {"haram"},
    "gluten_free": {"gluten"},
    "dairy_free": {"dairy"},
    "egg_free": {"egg"},
    "nut_free": {"nuts"},
}

FLAG_COLUMNS = [f"is_{d}" for d in DIETS]

# Major food allergens we can detect from ingredient names
# (nuts covers tree nuts and peanuts).
ALLERGENS = ["gluten", "dairy", "egg", "nuts", "soy", "sesame", "fish", "shellfish"]


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", str(text).lower().replace("_", " ")).strip()


def tag_ingredient(text: str) -> set[str]:
    """Categories an ingredient contains: meat, fish, shellfish, dairy, egg, honey,
    gluten, nuts, soy, sesame, haram."""
    t = _normalise(text)
    found = set()
    for cat, (pattern, exceptions) in _COMPILED.items():
        if any(exc in t for exc in exceptions):
            # Remove the excepted phrases, then check again: "butter and coconut milk"
            # must still count as dairy because of "butter".
            stripped = t
            for exc in exceptions:
                stripped = stripped.replace(exc, " ")
            if pattern.search(stripped):
                found.add(cat)
        elif pattern.search(t):
            found.add(cat)
    return found


def recipe_categories(ingredients: Iterable[str]) -> set[str]:
    cats: set[str] = set()
    for ing in ingredients:
        cats |= tag_ingredient(ing)
    return cats


def tag_recipe(ingredients: Iterable[str]) -> dict[str, bool]:
    """Diet flags for a recipe, e.g. {'is_vegan': False, 'is_halal': True, ...}."""
    cats = recipe_categories(ingredients)
    return {f"is_{diet}": not (banned & cats) for diet, banned in DIETS.items()}


def allergens(ingredients: Iterable[str]) -> list[str]:
    """Allergens present in a recipe, e.g. ['dairy', 'gluten'], for filtering."""
    cats = recipe_categories(ingredients)
    return [a for a in ALLERGENS if a in cats]


def find_violations(ingredients: Iterable[str], diet: str) -> list[tuple[str, str]]:
    """Ingredients that break `diet`, with the category that broke it.

    Used by C's guardrail: an LLM-modified recipe for a vegan user must return [].
    """
    if diet not in DIETS:
        raise ValueError(f"Unknown diet {diet!r}. Supported: {sorted(DIETS)}")
    banned = DIETS[diet]
    out = []
    for ing in ingredients:
        for cat in sorted(tag_ingredient(ing) & banned):
            out.append((ing, cat))
    return out
