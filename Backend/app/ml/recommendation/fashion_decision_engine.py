
from itertools import product


CATEGORY_ALIASES = {
    "shirt": "tops",
    "shirts": "tops",
    "tshirt": "tops",
    "t-shirts": "tops",
    "t shirt": "tops",
    "tshirts": "tops",
    "top": "tops",
    "tops": "tops",
    "blouse": "tops",
    "blouses": "tops",
    "kurta": "tops",
    "kurti": "tops",
    "sweater": "tops",
    "sweatshirt": "tops",
    "hoodie": "tops",

    "trouser": "bottoms",
    "trousers": "bottoms",
    "pant": "bottoms",
    "pants": "bottoms",
    "jeans": "bottoms",
    "shorts": "bottoms",
    "skirt": "bottoms",
    "skirts": "bottoms",
    "leggings": "bottoms",

    "dress": "all-body",
    "dresses": "all-body",
    "jumpsuit": "all-body",
    "saree": "all-body",

    "shoe": "shoes",
    "shoes": "shoes",
    "footwear": "shoes",
    "sneakers": "shoes",
    "boots": "shoes",
    "sandals": "shoes",
    "heels": "shoes",

    "jacket": "outerwear",
    "jackets": "outerwear",
    "coat": "outerwear",
    "coats": "outerwear",
    "blazer": "outerwear",
    "blazers": "outerwear",
}


NEUTRAL_COLORS = {
    "black", "white", "grey", "gray", "charcoal",
    "cream", "ivory", "beige", "tan", "brown",
    "navy", "denim", "silver"
}


COLOR_FAMILIES = {
    "red": "red",
    "maroon": "red",
    "burgundy": "red",
    "pink": "pink",
    "rose": "pink",
    "orange": "orange",
    "rust": "orange",
    "yellow": "yellow",
    "mustard": "yellow",
    "green": "green",
    "olive": "green",
    "lime": "green",
    "blue": "blue",
    "navy": "blue",
    "teal": "blue",
    "purple": "purple",
    "violet": "purple",
    "lavender": "purple",
    "brown": "brown",
    "tan": "brown",
    "beige": "brown",
    "cream": "brown",
    "ivory": "brown",
    "black": "black",
    "white": "white",
    "grey": "grey",
    "gray": "grey",
    "charcoal": "grey",
}


COMPLEMENTARY_COLORS = {
    frozenset(("red", "green")),
    frozenset(("blue", "orange")),
    frozenset(("purple", "yellow")),
}


ANALOGOUS_COLORS = {
    frozenset(("red", "orange")),
    frozenset(("orange", "yellow")),
    frozenset(("yellow", "green")),
    frozenset(("green", "blue")),
    frozenset(("blue", "purple")),
    frozenset(("purple", "red")),
}


def normalize_category(category):
    if isinstance(category, dict):
        category = category.get("name", "")

    value = str(category or "").strip().lower()

    if value in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[value]

    if value in {"tops", "bottoms", "all-body", "shoes", "outerwear"}:
        return value

    return "unknown"


def get_item_color(item):
    dominant_colors = item.get("dominant_colors")

    if dominant_colors and isinstance(dominant_colors, list):
        first_color = dominant_colors[0]

        if isinstance(first_color, dict):
            return first_color.get("name", "")

    return item.get("color") or item.get("colour") or ""


def normalize_color(color):
    value = str(color or "").strip().lower()

    if not value:
        return ""

    for name in COLOR_FAMILIES:
        if name in value:
            return COLOR_FAMILIES[name]

    return value


def get_pattern(item):
    pattern = str(item.get("pattern") or "").strip().lower()

    if not pattern:
        return "unknown"

    if pattern in {"solid", "plain"}:
        return "solid"

    return pattern


def score_color_pair(first, second):
    first_color = normalize_color(get_item_color(first))
    second_color = normalize_color(get_item_color(second))

    if not first_color or not second_color:
        return 0, "Colour compatibility could not be fully assessed."

    if first_color == second_color:
        return 3, "The similar colours create a coordinated look."

    first_neutral = first_color in NEUTRAL_COLORS
    second_neutral = second_color in NEUTRAL_COLORS

    if first_neutral or second_neutral:
        return 8, "The neutral colour makes the combination easy to coordinate."

    pair = frozenset((first_color, second_color))

    if pair in COMPLEMENTARY_COLORS:
        return 8, "The contrasting colours create a complementary combination."

    if pair in ANALOGOUS_COLORS:
        return 7, "The neighbouring colour tones create visual harmony."

    return 2, "The colours provide some contrast."


def evaluate_outfit(items):
    score = 50
    reasons = []

    for first, second in product(items, repeat=2):
        if first is second:
            continue

        # Evaluate each pair only once.
        if items.index(first) >= items.index(second):
            continue

        color_score, reason = score_color_pair(first, second)
        score += color_score
        reasons.append(reason)

        first_pattern = get_pattern(first)
        second_pattern = get_pattern(second)

        if first_pattern != "unknown" and second_pattern != "unknown":
            if first_pattern == "solid" or second_pattern == "solid":
                score += 2
            elif first_pattern == second_pattern:
                score += 1
                reasons.append("The similar patterns maintain a consistent look.")
            else:
                score -= 5
                reasons.append(
                    "Different patterns may compete for attention."
                )

    if len(items) == 2:
        score += 2

    if not reasons:
        reasons.append("The garment categories form a valid outfit.")

    score = max(0, min(score, 100))

    if score >= 65:
        label = "Strong match"
    elif score >= 55:
        label = "Good match"
    else:
        label = "Worth experimenting"

    return {
        "score": score,
        "match_label": label,
        "reasons": list(dict.fromkeys(reasons))
    }


def generate_combinations(items, max_candidates=300):
    tops = []
    bottoms = []
    all_body = []
    shoes = []
    outerwear = []

    for item in items:
        category = normalize_category(item.get("category"))

        if category == "tops":
            tops.append(item)
        elif category == "bottoms":
            bottoms.append(item)
        elif category == "all-body":
            all_body.append(item)
        elif category == "shoes":
            shoes.append(item)
        elif category == "outerwear":
            outerwear.append(item)

    candidates = []

    # Standard top and bottom outfits.
    for top, bottom in product(tops, bottoms):
        candidates.append([top, bottom])

        for shoe in shoes:
            candidates.append([top, bottom, shoe])

        for jacket in outerwear:
            candidates.append([top, bottom, jacket])

            for shoe in shoes:
                candidates.append([top, bottom, jacket, shoe])

    # One-piece outfits.
    for garment in all_body:
        for shoe in shoes:
            candidates.append([garment, shoe])

        for jacket in outerwear:
            candidates.append([garment, jacket])

            for shoe in shoes:
                candidates.append([garment, jacket, shoe])

    return candidates[:max_candidates]


def build_search_query(items, style=None, occasion=None):
    garment_descriptions = []

    for item in items:
        name = str(item.get("name") or "").strip()
        category = normalize_category(item.get("category"))
        color = get_item_color(item)

        description = " ".join(
            part for part in [color, name, category]
            if part
        )

        if description:
            garment_descriptions.append(description)

    query_parts = [
        "fashion outfit inspiration",
        *garment_descriptions
    ]

    if style:
        query_parts.append(str(style).strip())

    if occasion:
        query_parts.append(str(occasion).strip())

    return " ".join(query_parts)


def recommend_fashion_outfits(
    wardrobe_items,
    selected_item_id=None,
    top_k=5,
    style=None,
    occasion=None
):
    if top_k < 1 or top_k > 20:
        raise ValueError("top_k must be between 1 and 20.")

    if not wardrobe_items:
        return {
            "message": "Your wardrobe is empty.",
            "recommendations": []
        }

    if selected_item_id is not None:
        selected_item = next(
            (
                item for item in wardrobe_items
                if item.get("id") == selected_item_id
            ),
            None
        )

        if selected_item is None:
            raise ValueError("Selected wardrobe item was not found.")

        if normalize_category(selected_item.get("category")) == "unknown":
            return {
                "message": "The selected garment category is not supported.",
                "recommendations": []
            }

    candidates = generate_combinations(wardrobe_items)

    if selected_item_id is not None:
        candidates = [
            outfit for outfit in candidates
            if any(
                item.get("id") == selected_item_id
                for item in outfit
            )
        ]

    ranked = []

    for outfit in candidates:
        evaluation = evaluate_outfit(outfit)

        ranked.append({
            "items": outfit,
            "score": evaluation["score"],
            "match_label": evaluation["match_label"],
            "reasons": evaluation["reasons"]
        })

    ranked.sort(
        key=lambda result: result["score"],
        reverse=True
    )

    recommendations = []

    for result in ranked[:top_k]:
        items = result["items"]

        recommendations.append({
            "items": [
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "category": item.get("category"),
                    "color": get_item_color(item),
                    "image_url": item.get("image_url"),
                    "ownership": "owned"
                }
                for item in items
            ],
            "match_label": result["match_label"],
            "reasons": result["reasons"],
            "search_query": build_search_query(
                items,
                style=style,
                occasion=occasion
            )
        })

    return {
        "engine": "ENSTYRA Fashion Decision Engine",
        "recommendations": recommendations,
        "message": (
            "Recommendations generated successfully."
            if recommendations
            else "No complete outfits could be formed from the available wardrobe categories."
        )
    }
