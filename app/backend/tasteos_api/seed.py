"""Demo personas used in the live demo (idempotent)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .catalog import Catalog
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
        for i, (uname, recipe_id, rating) in enumerate(HISTORY):
            if uname == p["username"] and recipe_id in catalog:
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
