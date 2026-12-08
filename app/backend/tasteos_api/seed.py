"""Demo personas used in the live demo (idempotent)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .catalog import Catalog, popularity
from .db import FeedbackEvent, PantryItem, Profile, User, utcnow

PERSONAS = [
    {
        "username": "vegan_vera",
        "display_name": "Vera",
        "persona_blurb": "Vegan, tree-nut allergy. Loves Indian and Thai curries.",
        "profile": {
            "diets": ["vegan"],
            "allergies": ["tree-nut"],
            "cuisines": ["indian", "thai", "mexican"],
            "liked_ingredients": ["chickpeas", "coconut milk", "spinach"],
            "disliked_ingredients": ["mushrooms"],
        },
        "pantry": [
            "chickpeas",
            "coconut milk",
            "spinach",
            "onion",
            "garlic",
            "ginger",
            "tomato",
            "rice",
            "lentils",
            "lime",
            "avocado",
            "black beans",
            "cumin",
            "olive oil",
        ],
    },
    {
        "username": "gf_gabe",
        "display_name": "Gabe",
        "persona_blurb": "Coeliac (gluten-free). Quick weeknight dinners, likes Mexican and Japanese.",
        "profile": {
            "diets": ["gluten-free"],
            "allergies": ["gluten"],
            "cuisines": ["mexican", "japanese", "american"],
            "liked_ingredients": ["salmon", "avocado"],
            "disliked_ingredients": [],
        },
        "pantry": [
            "salmon",
            "rice",
            "avocado",
            "lime",
            "corn tortillas",
            "chicken breast",
            "potato",
            "lemon",
            "garlic",
            "olive oil",
            "egg",
            "cilantro",
        ],
    },
    {
        "username": "omni_omar",
        "display_name": "Omar",
        "persona_blurb": "Eats halal, no allergies. Big fan of Italian and Middle-Eastern food.",
        "profile": {
            "diets": ["halal"],
            "allergies": [],
            "cuisines": ["italian", "middle-eastern", "mediterranean"],
            "liked_ingredients": ["lamb", "feta", "garlic"],
            "disliked_ingredients": [],
        },
        "pantry": [
            "spaghetti",
            "ground beef",
            "tomato",
            "onion",
            "garlic",
            "parmesan",
            "olive oil",
            "egg",
            "flour",
            "milk",
            "butter",
            "chickpeas",
            "lemon",
            "parsley",
        ],
    },
]

# (username, recipe_id, rating) history so the feed is not cold for every persona
HISTORY = [
    ("omni_omar", 100015, 5),
    ("omni_omar", 100013, 4),
    ("omni_omar", 100009, 5),
    ("vegan_vera", 100001, 5),
    ("vegan_vera", 100037, 4),
]


def _history_for(persona: dict, catalog: Catalog) -> list[tuple[int, int]]:
    """Seeded ratings for a persona. With A's data-v1 the sample ids do not exist, so
    fall back to a few popular recipes that are safe for the persona and match a liked cuisine."""
    wanted = [(rid, r) for (u, rid, r) in HISTORY if u == persona["username"] and rid in catalog]
    if wanted:
        return wanted
    prof = persona["profile"]
    diets, allergies = set(prof["diets"]), set(prof["allergies"])
    safe = [
        r
        for r in catalog.all()
        if diets <= set(r["diet_tags"])
        and not allergies & set(r["allergens"])
        and r["cuisine"] in prof["cuisines"]
    ]
    safe.sort(key=popularity, reverse=True)
    return [(r["recipe_id"], 5 if i == 0 else 4) for i, r in enumerate(safe[:2])]


def seed_demo(db: Session, catalog: Catalog) -> int:
    created = 0
    for p in PERSONAS:
        if db.scalars(select(User).where(User.username == p["username"])).first():
            continue
        user = User(
            username=p["username"],
            display_name=p["display_name"],
            is_demo=True,
            persona_blurb=p["persona_blurb"],
        )
        user.profile = Profile(onboarded=True, **p["profile"])
        user.pantry_items = [PantryItem(ingredient=i) for i in p["pantry"]]
        db.add(user)
        db.flush()
        created += 1
        for i, (recipe_id, rating) in enumerate(_history_for(p, catalog)):
            db.add(
                FeedbackEvent(
                    user_id=user.id,
                    recipe_id=recipe_id,
                    event_type="rating",
                    rating=rating,
                    created_at=utcnow() - timedelta(days=10 - i),
                )
            )
    db.commit()
    return created
