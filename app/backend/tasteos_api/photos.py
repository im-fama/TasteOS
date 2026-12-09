"""Representative dish photos for recipes that come without one.

A's data-v1 (Food.com) has no images, so the app matches each recipe *name* against an ordered
list of dish types and shows a free-licence photo of that kind of dish. The photo is marked as
representative (``image_representative``) and the UI says so; it is not a photo of that recipe.

Rules are checked top to bottom, first match wins, so specific dishes ("cheesecake", "pot pie")
come before broad ones ("cake", "pie") and dish forms come before proteins ("chicken soup" shows
soup). Rules marked ``meat=True`` show meat or fish and are skipped for vegetarian/vegan recipes.
No match means no photo: the frontend then draws its illustrated cover instead.

Photos: TheMealDB / TheCocktailDB (free to use) and Wikimedia Commons (CC BY-SA).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_M = "https://www.themealdb.com/images/media/meals/"
_D = "https://www.thecocktaildb.com/images/media/drink/"
_W = "https://upload.wikimedia.org/wikipedia/commons/thumb/"


@dataclass(frozen=True)
class _Rule:
    pattern: re.Pattern[str]
    urls: tuple[str, ...]
    meat: bool = False
    courses: frozenset[str] | None = None  # only apply when the recipe's course is one of these


def _r(
    words: str, url: str | tuple[str, ...], meat: bool = False, courses: str | None = None
) -> _Rule:
    pat = re.compile(rf"\b(?:{words})(?:e?s)?\b")  # plurals too: "cobblers", "dishes"
    urls = (url,) if isinstance(url, str) else url
    return _Rule(pat, urls, meat, frozenset(courses.split()) if courses else None)


RULES: list[_Rule] = [
    # -- drinks ----------------------------------------------------------------
    _r(r"smoothies?|shakes?|milkshakes?|frappes?", _D + "xwqvur1468876473.jpg"),
    _r(r"hot chocolate|hot cocoa|cocoa", _D + "3nbu4a1487603196.jpg"),
    _r(r"lemonade|limeade|punch|spritzer|cooler|agua fresca", _D + "spvvxp1468924425.jpg"),
    _r(
        r"margaritas?|martinis?|cocktails?|sangria|mojitos?|daiquiris?", _D + "5noda61589575158.jpg"
    ),
    _r(r"eggnog|egg nog", _D + "xwrpsv1478820541.jpg"),
    _r(
        r"wine|mulled|glogg|rum|vodka|gin|tequila|whiskey|whisky|bourbon|liqueur|schnapps",
        _D + "txustu1473344310.jpg",
        courses="beverages",
    ),
    # -- desserts and baking ---------------------------------------------------
    _r(r"cheesecakes?", _M + "swttys1511385853.jpg"),
    _r(r"brownies?|blondies?", _M + "yypvst1511386427.jpg"),
    _r(
        r"cookies?|biscotti|snickerdoodles?|shortbread|macaroons?|thumbprints?",
        (
            _W + "b/b4/Choco_chip_cookie.png/500px-Choco_chip_cookie.png",
            _M + "yleo1y1784839077.jpg",
            _M + "qidask1779650423.jpg",
        ),
    ),
    _r(
        r"fudge|truffles?|candy|candies|toffee|brittle|bark|rocky road", _M + "vtxyxv1483567157.jpg"
    ),
    _r(r"bars|squares|krispie treats|rice krispies?", _M + "vwuprt1511813703.jpg"),
    _r(r"pancakes?|crepes?|flapjacks?|hotcakes?", _M + "rwuyqx1511383174.jpg"),
    _r(r"waffles?", _M + "0wmns51784837949.jpg"),
    _r(r"carrot cake", _M + "vrspxv1511722107.jpg"),
    _r(r"chocolate cake|chocolate torte|gateau|lava cake", _M + "tqtywx1468317395.jpg"),
    _r(
        r"cakes?|torte|bundt|pound cake|coffee cake|cupcakes?",
        (_M + "c0gmo31766594751.jpg", _M + "wxyvqq1511723401.jpg", _M + "qxuqtt1511724269.jpg"),
    ),
    _r(r"crumble|crisp|cobbler|betty", _M + "xvsurr1511719182.jpg"),
    _r(r"tarts?|tartlets?|galette", _M + "9kmyly1784660555.jpg"),
    _r(r"pot pie|chicken pie", _M + "xrrtss1511555269.jpg", meat=True),
    _r(r"shepherd'?s? pie|cottage pie", _M + "w8umt11583268117.jpg"),
    _r(r"pies?", _M + "stnxzp1784835840.jpg", courses="desserts"),
    _r(r"bread pudding", _M + "xqwwpy1483908697.jpg"),
    _r(
        r"rice pudding|kheer",
        _W + "4/40/Kheer_with_condensed_milk..JPG/960px-Kheer_with_condensed_milk..JPG",
    ),
    _r(r"puddings?|custard|flan|trifle", _M + "xqqqtu1511637379.jpg"),
    _r(r"souffle|mousse", _M + "twspvx1511784937.jpg"),
    # -- breakfast and eggs ----------------------------------------------------
    _r(r"omelets?|omelettes?|frittatas?|scrambled eggs?", _M + "yvpuuy1511797244.jpg"),
    _r(r"eggs benedict", _M + "1550440197.jpg", meat=True),
    _r(r"porridge|oatmeal|grits", _M + "sng9bm1765320170.jpg"),
    _r(
        r"avocado toast",
        _W + "5/5b/Avocado_toast_at_Voyager_Espresso_%2833134505776%29.jpg/"
        "960px-Avocado_toast_at_Voyager_Espresso_%2833134505776%29.jpg",
    ),
    # -- mains -----------------------------------------------------------------
    _r(r"pizzas?|flatbread pizza|calzones?", _M + "x0lk931587671540.jpg"),
    _r(r"lasagna|lasagne", _M + "wtsvxx1511296896.jpg", meat=True),
    _r(r"mac and cheese|macaroni and cheese|mac n cheese|macaroni", _M + "kpiu4t1782242131.jpg"),
    _r(r"bolognese|meat sauce|spaghetti and meatballs", _M + "sutysw1468247559.jpg", meat=True),
    _r(r"pesto", _W + "c/c9/BasilPesto.JPG/960px-BasilPesto.JPG"),
    _r(r"carbonara", _M + "llcbn01574260722.jpg", meat=True),
    _r(r"pasta salad", _M + "wvqpwt1468339226.jpg", meat=True),
    _r(
        r"pasta|spaghetti|penne|fettuccine|fettuccini|linguine|ziti|rigatoni|tortellini|ravioli"
        r"|alfredo|orzo|gnocchi|manicotti|shells",
        (
            _W + "b/b1/Caprese-1_%28tigher_crop%29.jpg/960px-Caprese-1_%28tigher_crop%29.jpg",
            _M + "wspuvp1511303478.jpg",
            _M + "ssyqwr1511451678.jpg",
        ),
    ),
    _r(r"pad thai", _M + "rg9ze01763479093.jpg", meat=True),
    _r(r"lo mein|chow mein|noodles?|ramen|udon|soba", _M + "6g3rso1763486069.jpg"),
    _r(r"enchiladas?", _M + "qtuwxu1468233098.jpg", meat=True),
    _r(
        r"tacos?|burritos?|fajitas?|quesadillas?|tostadas?|chimichangas?",
        _W + "7/73/001_Tacos_de_carnitas%2C_carne_asada_y_al_pastor.jpg/"
        "960px-001_Tacos_de_carnitas%2C_carne_asada_y_al_pastor.jpg",
        meat=True,
    ),
    _r(r"dal|dhal|daal|lentil curry", _M + "wuxrtu1483564410.jpg"),
    _r(
        r"tikka|tandoori|butter chicken",
        _W + "0/00/Chicken_tikka_masala_%28cropped%29.jpg/"
        "960px-Chicken_tikka_masala_%28cropped%29.jpg",
        meat=True,
    ),
    _r(
        r"curry|curried|masala|korma|vindaloo|biryani",
        _W + "8/8e/Chana_masala.jpg/960px-Chana_masala.jpg",
    ),
    _r(r"stir fry|stir fried|stirfry", _M + "minfsc1763766806.jpg"),
    _r(r"fried rice", _M + "wuyd2h1765655837.jpg", meat=True),
    _r(r"sushi|maki|california rolls?", _M + "g046bb1663960946.jpg"),
    _r(r"risotto|pilaf|pilau|rice and beans|rice", _M + "j8c1d51782772399.jpg"),
    _r(r"chili|chilli|chile con carne", _M + "uwxqwy1483389553.jpg"),
    _r(r"french onion soup|onion soup", _M + "xvrrux1511783685.jpg"),
    _r(r"tomato soup|tomato basil soup|tomato bisque|gazpacho", _M + "stpuws1511191310.jpg"),
    _r(r"miso", _W + "e/e8/Miso_Soup_001.jpg/960px-Miso_Soup_001.jpg"),
    _r(r"chowder|corn soup|potato soup|bisque|cream of", _M + "yf5eyw1783804464.jpg"),
    _r(r"soups?", _W + "6/61/EgFoodLentilSoup.jpg/960px-EgFoodLentilSoup.jpg"),
    _r(r"stews?|goulash|pot roast|ragout|ragu", _M + "sxxpst1468569714.jpg", meat=True),
    _r(r"casseroles?|hotdish|gratin|au gratin|scalloped", _M + "vptwyt1511450962.jpg"),
    _r(r"ratatouille", _M + "wrpwuu1511786491.jpg"),
    _r(r"shakshuka", _M + "g373701551450225.jpg"),
    _r(r"burgers?|cheeseburgers?|hamburgers?|sliders?", _M + "44bzep1761848278.jpg", meat=True),
    _r(r"meatloaf|meat loaf|meatballs?", _M + "ypuxtw1511297463.jpg", meat=True),
    _r(r"sloppy joes?", _M + "atd5sh1583188467.jpg", meat=True),
    _r(
        r"sandwich(?:es)?|panini|subs?|hoagies?|wraps?|po boy",
        _M + "djdg8l1784578885.jpg",
        meat=True,
    ),
    _r(r"grilled cheese|sandwich(?:es)?|panini|wraps?", _M + "xutquv1505330523.jpg"),
    _r(r"kebabs?|kabobs?|skewers?|souvlaki", _M + "prjve31763486864.jpg", meat=True),
    _r(r"falafel", _M + "ae6clc1760524712.jpg"),
    _r(
        r"pot stickers?|potstickers?|dumplings?|gyoza|wontons?",
        _M + "sfahy01763752319.jpg",
        meat=True,
    ),
    _r(r"schnitzel|cutlets?|tonkatsu", _M + "lwsnkl1604181187.jpg", meat=True),
    # -- salads, dips and sides -----------------------------------------------
    _r(r"potato salad", _M + "5q88l31784664151.jpg"),
    _r(r"coleslaw|slaw", _M + "e2g2r21764367568.jpg"),
    _r(
        r"chicken salad|turkey salad|tuna salad|shrimp salad|cobb|nicoise",
        _M + "t5rgav1784659936.jpg",
        meat=True,
    ),
    _r(
        r"salads?",
        (
            _W + "f/f2/Greece_Food_Horiatiki.JPG/960px-Greece_Food_Horiatiki.JPG",
            _M + "bqx8mc1782684286.jpg",
            _M + "fqpqml1764359125.jpg",
        ),
    ),
    _r(
        r"guacamole|salsa|pico de gallo",
        _W + "6/64/Guacamole_IMGP1271.jpg/960px-Guacamole_IMGP1271.jpg",
    ),
    _r(r"hummus|houmous|bean dip|dips?|spreads?", _M + "gpon5u1763801180.jpg"),
    _r(
        r"breads?|loaf|rolls|buns|focaccia|naan|pita",
        (_M + "lmc6r51764365554.jpg", _M + "hem6gk1784664868.jpg"),
    ),
    # -- proteins (when the name names no dish form) --------------------------
    _r(r"wings?", _M + "feh9k21784665694.jpg", meat=True),
    _r(r"tofu|tempeh", _M + "minfsc1763766806.jpg"),
    _r(r"salmon", _M + "1548772327.jpg", meat=True),
    _r(r"shrimp|prawns?|scampi|scallops?|crab|lobster", _M + "fpl3mv1766433431.jpg", meat=True),
    _r(r"tuna", _M + "yypwwq1511304979.jpg", meat=True),
    _r(
        r"fish|cod|tilapia|halibut|haddock|trout|catfish|snapper|mahi",
        _M + "1520084413.jpg",
        meat=True,
    ),
    _r(r"pork chops?|chops", _M + "h3ijwo1581013377.jpg", meat=True),
    _r(r"sausages?|bratwurst|kielbasa|chorizo", _M + "st1ifa1583267248.jpg", meat=True),
    _r(r"ham|pork|tenderloin|ribs|pulled pork|bacon", _M + "w36ets1764362474.jpg", meat=True),
    _r(
        r"chicken|hens?|poultry|turkey",
        (
            _W + "d/d9/Max%27s_Roasted_Chicken_-_Evan_Swigart.jpg/"
            "960px-Max%27s_Roasted_Chicken_-_Evan_Swigart.jpg",
            _M + "qpxvuq1511798906.jpg",
            _M + "cj56fs1762340001.jpg",
            _M + "kvbotn1581012881.jpg",
        ),
        meat=True,
    ),
    _r(r"steaks?|sirloin|ribeye|flank", _M + "vussxq1511882648.jpg", meat=True),
    _r(r"brisket|roast beef|beef|roast", _M + "ursuup1487348423.jpg", meat=True),
    _r(r"lamb|mutton", _M + "yuwtuu1511295751.jpg", meat=True),
    # -- vegetable sides (after proteins) ------------------------------------
    _r(r"sweet potato(?:es)?|yams?", _M + "z458v91763817681.jpg"),
    _r(r"potato(?:es)?|hash browns?|fries|wedges|tater", _M + "1550441882.jpg"),
    _r(r"baked beans|beans", _M + "9tddhg1764443699.jpg"),
    _r(r"cabbage", _M + "e2g2r21764367568.jpg"),
    _r(r"broccoli", _M + "kvbotn1581012881.jpg", meat=True),
    _r(r"spinach", _M + "lyr07q1782505714.jpg"),
    # -- drinks that share words with food (after "tea cake", "coffee cake") ---
    _r(
        r"iced coffee|coffee|latte|mocha|cappuccino",
        _D + "ytprxy1454513855.jpg",
        courses="beverages",
    ),
    _r(r"iced tea|tea|chai", _D + "trvwpu1441245568.jpg", courses="beverages"),
]

_VEGETARIAN = {"vegetarian", "vegan"}


_SAUCE = re.compile(r"\b(?:sauce|dressing|gravy|marinade|glaze|syrup|jam|jelly|relish|rub)\b")
_SAUCE_PHOTOS = re.compile(r"\b(?:pesto|guacamole|salsa|pico de gallo|hummus|dips?)\b")


def representative_photo(
    name: str, course: str | None, diet_tags: list[str], key: int = 0
) -> str | None:
    """Return a photo URL for this kind of dish, or None if nothing fits well.

    ``key`` (the recipe id) picks between a rule's alternate photos, so neighbouring
    recipes of the same kind do not all show the same picture.
    """
    text = re.sub(r"[^a-z' ]+", " ", name.lower()).replace("'s ", " ")
    if (course == "sauces" or _SAUCE.search(text)) and not _SAUCE_PHOTOS.search(text):
        if course in (None, "sauces", "condiments-etc"):
            return None  # a chili *sauce* is not a bowl of chili
    veggie = bool(_VEGETARIAN & set(diet_tags))
    for rule in RULES:
        if rule.meat and veggie:
            continue
        if rule.courses is not None and course not in rule.courses:
            continue
        if rule.pattern.search(text):
            return rule.urls[key % len(rule.urls)]
    return None
