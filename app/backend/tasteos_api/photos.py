"""Representative dish photos for recipes that come without one.

A's data-v1 (Food.com) has no images, so the app matches each recipe *name* against an ordered
list of dish types and shows a free-licence photo of that kind of dish. The photo is marked as
representative (``image_representative``) and the UI says so; it is not a photo of that recipe.

Rules are checked top to bottom, first match wins, so specific dishes ("cheesecake", "pot pie")
come before broad ones ("cake", "pie") and dish forms come before proteins ("chicken soup" shows
soup). Rules marked ``meat=True`` show meat or fish and are skipped for vegetarian/vegan recipes.
Sauces and spreads have their own photos, and a recipe that matches nothing gets a meat-free
photo for its course, so every recipe has one.

Photos: TheMealDB / TheCocktailDB (free to use) and Wikimedia Commons (CC BY-SA).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_M = "https://www.themealdb.com/images/media/meals/"
_D = "https://www.thecocktaildb.com/images/media/drink/"
_W = "https://upload.wikimedia.org/wikipedia/commons/thumb/"
_WO = "https://upload.wikimedia.org/wikipedia/commons/"  # originals, for small images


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
    _r(
        r"banana bread|zucchini bread|pumpkin bread|quick bread",
        _W + "5/55/Banana_bread_slices.jpg/960px-Banana_bread_slices.jpg",
    ),
    _r(r"muffins?", _W + "2/25/NCI_Visuals_Food_Muffins.jpg/960px-NCI_Visuals_Food_Muffins.jpg"),
    _r(r"scones?", _W + "2/2a/Scone_varieties.jpg/960px-Scone_varieties.jpg"),
    _r(
        r"cornbread|corn bread|johnnycakes?|corn muffins?",
        _W + "7/7a/Skillet_cornbread_%28cropped%29.jpg/960px-Skillet_cornbread_%28cropped%29.jpg",
    ),
    _r(
        r"cinnamon rolls?|sticky buns?|cinnamon buns?",
        _W + "a/ad/Cinnamon_roll_in_Stockholm.jpg/960px-Cinnamon_roll_in_Stockholm.jpg",
    ),
    _r(
        r"doughnuts?|donuts?|beignets?|zeppole|churros?",
        _W + "a/a5/Glazed-Donut.jpg/960px-Glazed-Donut.jpg",
    ),
    _r(r"baklava", _M + "ytme8t1764111401.jpg"),
    _r(
        r"turkish delight|lokum",
        _W + "b/bc/TurkishDelightDisplay.jpg/960px-TurkishDelightDisplay.jpg",
    ),
    _r(
        r"tiramisu",
        _W + "5/58/Tiramisu_-_Raffaele_Diomede.jpg/960px-Tiramisu_-_Raffaele_Diomede.jpg",
    ),
    _r(
        r"panna cotta",
        _W
        + "8/80/Panna_Cotta_with_cream_and_garnish.jpg/960px-Panna_Cotta_with_cream_and_garnish.jpg",
    ),
    _r(r"meringues?|pavlova", _W + "6/67/Pavlova_dessert.JPG/960px-Pavlova_dessert.JPG"),
    _r(
        r"eclairs?|cream puffs?|profiteroles?",
        _W
        + "4/4c/Two_Safeway_Chocolate_Eclairs_%2819043880936%29.jpg/960px-Two_Safeway_Chocolate_Eclairs_%2819043880936%29.jpg",
    ),
    _r(
        r"cannoli",
        _W
        + "a/ad/Cannoli_siciliani_al_Caff%C3%A8_Impero%2C_ad_Alcamo.jpg/960px-Cannoli_siciliani_al_Caff%C3%A8_Impero%2C_ad_Alcamo.jpg",
    ),
    _r(
        r"ice cream|gelato|frozen yogurt|semifreddo",
        _WO + "f/f3/Vanilla_Ice_Cream_Cone_at_Camp_Manitoulin.jpg",
    ),
    _r(
        r"sorbet|sherbet|granita|popsicles?|ice pops?|slush(?:ie|y)?s?",
        _W + "3/3f/Strawberry_sorbet_zoomed.jpg/960px-Strawberry_sorbet_zoomed.jpg",
    ),
    _r(
        r"popcorn|kettle corn",
        _W + "d/d6/Popcorn_-_Studio_-_2011.jpg/960px-Popcorn_-_Studio_-_2011.jpg",
    ),
    _r(
        r"pralines?|brittle|candied (?:pecans|walnuts|almonds|nuts)|spiced (?:pecans|nuts)|sugared (?:pecans|nuts)",
        _W + "7/7d/Brittle_made_of_Hazelnuts.jpg/960px-Brittle_made_of_Hazelnuts.jpg",
    ),
    _r(
        r"trail mix|snack mix|chex mix|gorp|party mix",
        _W
        + "f/fd/2021-05-15_04_45_03_A_sample_of_Kirkland_Trail_Mix_in_the_Dulles_section_of_Sterling%2C_Loudoun_County%2C_Virginia.jpg/960px-2021-05-15_04_45_03_A_sample_of_Kirkland_Trail_Mix_in_the_Dulles_section_of_Sterling%2C_Loudoun_County%2C_Virginia.jpg",
    ),
    _r(r"granola|muesli", _WO + "9/94/Granola%2C_yogurt%2C_fruit._%2816696981528%29.jpg"),
    _r(
        r"parfaits?",
        _W
        + "7/73/Parfait_samples_by_pinguino_in_Osaka%2C_Japan.jpg/960px-Parfait_samples_by_pinguino_in_Osaka%2C_Japan.jpg",
    ),
    _r(
        r"fruit salad|ambrosia|fruit cup",
        _W + "7/74/Fruktsallad_%28Fruit_salad%29.jpg/960px-Fruktsallad_%28Fruit_salad%29.jpg",
    ),
    _r(r"pecan pie", _W + "b/bf/My_first_pecan_pie%21.jpg/960px-My_first_pecan_pie%21.jpg"),
    _r(r"pumpkin pie", _W + "e/e8/Pumpkin-Pie-Whole-Slice.jpg/960px-Pumpkin-Pie-Whole-Slice.jpg"),
    _r(
        r"sweet potato pie",
        _W
        + "b/b6/Sweet_Potato_Pie_%2826196501606%29.jpg/960px-Sweet_Potato_Pie_%2826196501606%29.jpg",
    ),
    _r(r"shortcakes?", _M + "9kmyly1784660555.jpg"),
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
    _r(r"caramels?|dulce de leche|butterscotch", _W + "8/89/Caramel-2.jpg/960px-Caramel-2.jpg"),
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
    _r(r"french toast", _W + "4/42/FrenchToast.JPG/960px-FrenchToast.JPG"),
    _r(r"quiches?", _W + "2/29/Quiche.jpg/960px-Quiche.jpg"),
    _r(
        r"breakfast burritos?",
        _W + "1/15/New_Mexican_breakfast_burrito.jpg/960px-New_Mexican_breakfast_burrito.jpg",
        meat=True,
    ),
    _r(r"omelets?|omelettes?|frittatas?|scrambled eggs?", _M + "yvpuuy1511797244.jpg"),
    _r(r"eggs benedict", _M + "1550440197.jpg", meat=True),
    _r(r"porridge|oatmeal|grits", _M + "sng9bm1765320170.jpg"),
    _r(
        r"avocado toast",
        _W + "5/5b/Avocado_toast_at_Voyager_Espresso_%2833134505776%29.jpg/"
        "960px-Avocado_toast_at_Voyager_Espresso_%2833134505776%29.jpg",
    ),
    _r(
        r"deviled eggs?|devilled eggs?|stuffed eggs?|boiled eggs?|poached eggs?|fried eggs?|baked eggs?|easy eggs?|eggs",
        _W + "c/cc/Soft-boiled-egg.jpg/960px-Soft-boiled-egg.jpg",
    ),
    _r(
        r"bruschetta|crostini",
        (
            _W
            + "1/1f/2014_Bruschetta_The_Larder_Chiang_Mai.jpg/960px-2014_Bruschetta_The_Larder_Chiang_Mai.jpg",
            _W + "d/d4/Crostini_by_Charles_Haynes.jpg/960px-Crostini_by_Charles_Haynes.jpg",
        ),
    ),
    _r(r"garlic bread|garlic toast", _W + "5/59/Garlicbread.jpg/960px-Garlicbread.jpg"),
    _r(r"toast", _W + "3/35/Toast-3.jpg/960px-Toast-3.jpg"),
    _r(r"bagels?", _W + "8/85/Bagel_with_sesame_3.jpg/960px-Bagel_with_sesame_3.jpg"),
    _r(
        r"pretzels?",
        _W + "3/30/BrezelnSalz02_%28cropped%29.JPG/960px-BrezelnSalz02_%28cropped%29.JPG",
    ),
    _r(
        r"pakoras?|bhajis?|fritters?",
        _W + "9/96/Carrot_%26_Chickpea_Fritters.jpg/960px-Carrot_%26_Chickpea_Fritters.jpg",
    ),
    _r(r"hush ?pupp(?:y|ies)", _WO + "3/31/Hushpuppies_5stack.jpg"),
    # -- mains -----------------------------------------------------------------
    _r(
        r"gumbo|jambalaya|etouffee",
        (_W + "5/5a/Gumbo.JPG/960px-Gumbo.JPG", _WO + "e/e0/Homemade_Jambalaya.JPG"),
        meat=True,
    ),
    _r(
        r"shawarma|gyros?|doner",
        (
            _W + "0/00/Shawarma_2.jpg/960px-Shawarma_2.jpg",
            _W + "c/c7/Pita_giros.JPG/960px-Pita_giros.JPG",
        ),
        meat=True,
    ),
    _r(r"fondue", _W + "c/c4/Fondue_dish.jpg/960px-Fondue_dish.jpg"),
    _r(r"nachos", _W + "8/87/Nachos-cheese.jpg/960px-Nachos-cheese.jpg"),
    _r(
        r"spring rolls?|egg rolls?|summer rolls?",
        _W + "1/1e/Spring_Rolls_%283357696061%29.jpg/960px-Spring_Rolls_%283357696061%29.jpg",
    ),
    _r(
        r"stuffed (?:bell )?peppers?",
        _W + "2/20/Quinoa_stuffed_peppers.jpg/960px-Quinoa_stuffed_peppers.jpg",
    ),
    _r(
        r"tabbouleh|tabouli|tabouleh|couscous|quinoa",
        (
            _W + "a/ac/Tabouleh_1.JPG/960px-Tabouleh_1.JPG",
            _W
            + "0/0c/Moroccan_cuscus%2C_from_Casablanca%2C_September_2018.jpg/960px-Moroccan_cuscus%2C_from_Casablanca%2C_September_2018.jpg",
        ),
    ),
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
    _r(r"meatloaf|meatloaves|meat loaf|meatballs?", _M + "ypuxtw1511297463.jpg", meat=True),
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
        r"fish|swordfish|cod|tilapia|halibut|haddock|trout|catfish|snapper|mahi|mahi mahi|sole|flounder|bass|perch|grouper",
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
    _r(
        r"mashed potato(?:es)?|smashed potato(?:es)?|mash",
        _W + "5/51/Sous_vide_mashed_potatoes.jpg/960px-Sous_vide_mashed_potatoes.jpg",
    ),
    _r(r"potato(?:es)?|hash browns?|fries|wedges|tater", _M + "1550441882.jpg"),
    _r(r"baked beans|beans", _M + "9tddhg1764443699.jpg"),
    _r(r"cabbage", _M + "e2g2r21764367568.jpg"),
    _r(r"broccoli", _M + "kvbotn1581012881.jpg", meat=True),
    _r(r"spinach", _M + "lyr07q1782505714.jpg"),
    _r(r"lentils?", _M + "vpxyqt1511464175.jpg"),
    _r(
        r"refried beans|black beans|pinto beans",
        _W + "5/51/Frijoles_refritos.jpg/960px-Frijoles_refritos.jpg",
    ),
    _r(
        r"edamame",
        _W + "e/e7/Edamame_by_Zesmerelda_in_Chicago.jpg/960px-Edamame_by_Zesmerelda_in_Chicago.jpg",
    ),
    _r(r"creamed corn", _W + "f/f8/Creamed_corn.jpg/960px-Creamed_corn.jpg"),
    _r(
        r"succotash",
        _W + "5/5c/Corn_%26_Beans_%2815392776377%29.jpg/960px-Corn_%26_Beans_%2815392776377%29.jpg",
    ),
    _r(
        r"corn on the cob|elote|corn",
        _W + "f/f5/CookedCornOnTheCob.JPG/960px-CookedCornOnTheCob.JPG",
    ),
    _r(r"carrots?", _M + "o2cd4r1764113576.jpg"),
    _r(
        r"green bean casserole", _W + "7/73/Green_bean_casserole.jpg/960px-Green_bean_casserole.jpg"
    ),
    _r(
        r"green beans|string beans|haricots? verts?",
        _W + "a/a0/Heaps_of_beans.jpg/960px-Heaps_of_beans.jpg",
    ),
    _r(
        r"black eyed peas?|black-eyed peas?",
        _W + "3/30/Black-eyed_peas_close_up.jpg/960px-Black-eyed_peas_close_up.jpg",
    ),
    _r(
        r"snow peas|sugar snap peas|peas",
        _W
        + "b/bc/Doperwt_rijserwt_peulen_Pisum_sativum.jpg/960px-Doperwt_rijserwt_peulen_Pisum_sativum.jpg",
    ),
    _r(
        r"collard greens|collards|greens|kale|chard",
        (
            _W + "e/e9/Collard-Greens-Bundle.jpg/960px-Collard-Greens-Bundle.jpg",
            _W + "2/20/Boerenkool.jpg/960px-Boerenkool.jpg",
        ),
    ),
    _r(
        r"zucchini|courgettes?|squash",
        _W + "9/92/CSA-Striped-Zucchini.jpg/960px-CSA-Striped-Zucchini.jpg",
    ),
    _r(r"cauliflower", _W + "2/2f/Chou-fleur_02.jpg/960px-Chou-fleur_02.jpg"),
    _r(
        r"brussels? sprouts?",
        _W + "2/23/Brussels_sprout_closeup.jpg/960px-Brussels_sprout_closeup.jpg",
    ),
    _r(r"artichokes?", _W + "6/6d/Artichoke_J1.jpg/960px-Artichoke_J1.jpg"),
    _r(r"eggplants?|aubergines?|baba ghanoush", _M + "c7lzrl1683208757.jpg"),
    _r(
        r"fried green tomato(?:es)?",
        _W + "a/a9/Fried_green_tomatoes.jpg/960px-Fried_green_tomatoes.jpg",
    ),
    _r(
        r"mushrooms?|portobellos?|portabellas?",
        _WO + "5/59/Baby_bella_mushrooms_being_saut%C3%A9ed.jpg",
    ),
    _r(r"pickles?|pickled", _W + "b/bb/Pickle.jpg/960px-Pickle.jpg"),
    _r(
        r"cheese ball|cheese platter|cheese board|cheese log",
        _W + "2/2f/International_cheese_platters.jpg/960px-International_cheese_platters.jpg",
    ),
    # -- drinks that share words with food (after "tea cake", "coffee cake") ---
    _r(
        r"iced coffee|coffee|latte|mocha|cappuccino",
        _D + "ytprxy1454513855.jpg",
        courses="beverages",
    ),
    _r(r"iced tea|tea|chai", _D + "trvwpu1441245568.jpg", courses="beverages"),
]

_VEGETARIAN = {"vegetarian", "vegan"}

# Sauces, dressings and spreads: matched on their own so that "hot dog chili sauce" shows a sauce,
# not a bowl of chili. Also tried after RULES for names that name no dish ("peach amaretto butter").
CONDIMENT_RULES: list[_Rule] = [
    _r(
        r"cranberry sauce|cranberry relish",
        _W + "0/07/Cranberry_Sauce_%283617909597%29.jpg/960px-Cranberry_Sauce_%283617909597%29.jpg",
    ),
    _r(r"applesauce|apple sauce", _WO + "f/fa/Applesauce.jpg"),
    _r(r"chutney|relish", _W + "1/14/Chutneykarnataka.jpg/960px-Chutneykarnataka.jpg"),
    _r(
        r"marmalade",
        _W + "3/30/Homemade_marmalade%2C_England.jpg/960px-Homemade_marmalade%2C_England.jpg",
    ),
    _r(r"lemon curd|lime curd|curd", _W + "5/50/Lemoncurd.jpg/960px-Lemoncurd.jpg"),
    _r(
        r"(?:apple|peach|pear|plum|pumpkin|fruit|apricot|cranberry|amaretto) butter",
        _W + "d/dd/Powidl1.png/960px-Powidl1.png",
    ),
    _r(
        r"jams?|jelly|jellies|preserves|conserves?|compote",
        _W + "2/21/Fruits_jam_variants.jpg/960px-Fruits_jam_variants.jpg",
    ),
    _r(
        r"dressing|vinaigrette",
        _W
        + "9/98/Vinaigrette_dressing_with_a_chopped_salad.jpg/960px-Vinaigrette_dressing_with_a_chopped_salad.jpg",
    ),
    _r(
        r"sambal|sriracha|harissa|hot sauce|chili sauce|chile sauce|pepper sauce|hot pepper",
        (
            _W + "a/a3/Fermented_hot_sauce.jpg/960px-Fermented_hot_sauce.jpg",
            _W + "c/c5/Sambal_cobek.JPG/960px-Sambal_cobek.JPG",
        ),
    ),
    _r(
        r"marinara|tomato sauce|pasta sauce|pizza sauce|spaghetti sauce|arrabbiata|puttanesca",
        _W
        + "5/52/Fresh_Tomato_Sauce_%28Unsplash%29.jpg/960px-Fresh_Tomato_Sauce_%28Unsplash%29.jpg",
    ),
    _r(r"tapenade", _WO + "6/61/Cuillere_de_tapenade.jpg"),
    _r(
        r"sauce|gravy|marinade|glaze|syrup|aioli|mayonnaise|mayo|roux|rub|seasoning",
        _W + "8/88/Wine_sauces_on_the_sauceboat.jpg/960px-Wine_sauces_on_the_sauceboat.jpg",
    ),
]

# Last resort, by course, so every recipe gets a photo. All meat-free, so safe for any diet.
_SIDES = (
    _WO + "3/37/Ratatouille_home_cooked.jpg",
    _M + "o2cd4r1764113576.jpg",
    _W
    + "0/0c/Moroccan_cuscus%2C_from_Casablanca%2C_September_2018.jpg/960px-Moroccan_cuscus%2C_from_Casablanca%2C_September_2018.jpg",
    _W + "8/82/Colourful_bean_salad.jpg/960px-Colourful_bean_salad.jpg",
)
COURSE_FALLBACK: dict[str | None, tuple[str, ...]] = {
    "desserts": (
        _W + "a/ab/Desserts.jpg/960px-Desserts.jpg",
        _W
        + "8/80/Panna_Cotta_with_cream_and_garnish.jpg/960px-Panna_Cotta_with_cream_and_garnish.jpg",
        _M + "xqqqtu1511637379.jpg",
    ),
    "breads": (
        _W
        + "b/b8/Bread_rolls_at_a_bakery_%28cropped%29.jpg/960px-Bread_rolls_at_a_bakery_%28cropped%29.jpg",
        _M + "lmc6r51764365554.jpg",
    ),
    "breakfast": (
        _WO + "9/94/Granola%2C_yogurt%2C_fruit._%2816696981528%29.jpg",
        _W + "4/42/FrenchToast.JPG/960px-FrenchToast.JPG",
        _W + "b/b9/Dutchbaby-DSCN8394.JPG/960px-Dutchbaby-DSCN8394.JPG",
    ),
    "beverages": (
        _W + "0/0c/Kiwi_Smoothie.jpg/960px-Kiwi_Smoothie.jpg",
        _W + "1/10/Lemonade_-_27682817724.jpg/960px-Lemonade_-_27682817724.jpg",
        _W + "e/ef/Iced_Tea_from_flickr.jpg/960px-Iced_Tea_from_flickr.jpg",
    ),
    "appetizers": (
        _W
        + "1/1f/2014_Bruschetta_The_Larder_Chiang_Mai.jpg/960px-2014_Bruschetta_The_Larder_Chiang_Mai.jpg",
        _W + "d/d4/Crostini_by_Charles_Haynes.jpg/960px-Crostini_by_Charles_Haynes.jpg",
        _W + "2/2f/International_cheese_platters.jpg/960px-International_cheese_platters.jpg",
    ),
    "main-dish": (
        _M + "vpxyqt1511464175.jpg",
        _W + "2/20/Quinoa_stuffed_peppers.jpg/960px-Quinoa_stuffed_peppers.jpg",
        _W + "8/8e/Chana_masala.jpg/960px-Chana_masala.jpg",
        _M + "ssyqwr1511451678.jpg",
    ),
    "lunch": (
        _M + "xutquv1505330523.jpg",
        _W + "d/d4/Crostini_by_Charles_Haynes.jpg/960px-Crostini_by_Charles_Haynes.jpg",
        _W + "8/82/Colourful_bean_salad.jpg/960px-Colourful_bean_salad.jpg",
    ),
    "salads": (
        _W + "f/f2/Greece_Food_Horiatiki.JPG/960px-Greece_Food_Horiatiki.JPG",
        _W + "8/82/Colourful_bean_salad.jpg/960px-Colourful_bean_salad.jpg",
    ),
    "sauces": (
        _W + "8/88/Wine_sauces_on_the_sauceboat.jpg/960px-Wine_sauces_on_the_sauceboat.jpg",
    ),
    "side-dishes": _SIDES,
}

_SAUCE = re.compile(
    r"\b(?:sauce|dressing|vinaigrette|gravy|marinade|glaze|syrup|jam|jelly|preserves|marmalade"
    r"|chutney|relish|rub|seasoning|aioli|mayonnaise|sambal|tapenade)\b"
)
_SAUCE_PHOTOS = re.compile(r"\b(?:pesto|guacamole|salsa|pico de gallo|hummus|dips?)\b")
_DISH_WITH = re.compile(r" (?:with|in|on|over) ")


def _first(rules: list[_Rule], text: str, course: str | None, veggie: bool, key: int) -> str | None:
    for rule in rules:
        if rule.meat and veggie:
            continue
        if rule.courses is not None and course not in rule.courses:
            continue
        if rule.pattern.search(text):
            return rule.urls[key % len(rule.urls)]
    return None


def representative_photo(name: str, course: str | None, diet_tags: list[str], key: int = 0) -> str:
    """Return a photo URL for this kind of dish.

    Order: sauces and spreads, then dish types (RULES), then condiments named anywhere, then a
    meat-free photo for the recipe's course. ``key`` (the recipe id) picks between alternate
    photos, so neighbouring recipes of the same kind do not all show the same picture.
    """
    text = re.sub(r"[^a-z' ]+", " ", name.lower()).replace("'s ", " ")
    text = re.sub(r"\s+", " ", text).strip()
    veggie = bool(_VEGETARIAN & set(diet_tags))
    # "Chicken in raspberry marinade" is a chicken dish; "raspberry marinade" is a marinade.
    head = _DISH_WITH.split(text, maxsplit=1)[0]
    is_condiment = course == "sauces" or bool(_SAUCE.search(head))
    if (
        is_condiment
        and not _SAUCE_PHOTOS.search(text)
        and course in (None, "sauces", "condiments-etc")
    ):
        photo = _first(CONDIMENT_RULES, text, course, veggie, key)
    else:
        photo = _first(RULES, text, course, veggie, key) or _first(
            CONDIMENT_RULES, text, course, veggie, key
        )
    if photo:
        return photo
    options = COURSE_FALLBACK.get(course, _SIDES)
    return options[key % len(options)]
