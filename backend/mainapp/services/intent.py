import re
from dataclasses import dataclass, field

RECIPE_PATTERN = re.compile(
    r"在家|做饭|做菜|菜谱|食谱|下厨|一锅|快手|晚餐做|午餐做|低脂川菜"
)
RESTAURANT_PATTERN = re.compile(
    r"附近|出去吃|到店|餐馆|餐厅|聚餐|探店|人均|外面|外卖|堂食"
)
BOTH_PATTERN = re.compile(r"帮我决定|要么|还是|都可以|都行|两个都")

CUISINES = ["川菜", "家常菜", "粤菜", "江浙菜", "湘菜", "火锅", "日料", "融合菜"]

GOAL_CODE_MAP = {
    "低脂": "low_fat",
    "减脂": "low_fat",
    "控糖": "sugar_control",
    "低糖": "sugar_control",
    "低嘌呤": "low_purine",
    "低钠": "low_sodium",
    "清淡": "light_diet",
}


@dataclass
class IntentResult:
    intent: str
    confidence: float
    slots: dict = field(default_factory=dict)
    decision_summary: str = ""


def _first_number(pattern: str, text: str) -> float | None:
    match = re.search(pattern, text)
    return float(match.group(1)) if match else None


def detect_intent(
    query: str,
    *,
    client_context: dict | None = None,
    options: dict | None = None,
) -> IntentResult:
    client_context = client_context or {}
    options = options or {}
    text = query.strip()

    wants_recipe = bool(RECIPE_PATTERN.search(text))
    wants_restaurant = bool(RESTAURANT_PATTERN.search(text))

    if BOTH_PATTERN.search(text) or (wants_recipe and wants_restaurant):
        intent = "both"
        confidence = 0.93
    elif wants_restaurant:
        intent = "restaurant"
        confidence = 0.91
    elif wants_recipe:
        intent = "recipe"
        confidence = 0.92
    else:
        intent = "recipe"
        confidence = 0.55

    budget = _first_number(r"人均\s*(\d+(?:\.\d+)?)", text)
    if budget is None:
        budget = _first_number(r"(\d+(?:\.\d+)?)\s*元", text)
    if budget is None and client_context.get("budget_per_person") is not None:
        budget = float(client_context["budget_per_person"])

    party_size = _first_number(r"(\d+)\s*(?:个?人|位)", text)
    if party_size is None and client_context.get("party_size") is not None:
        party_size = float(client_context["party_size"])

    radius = _first_number(r"(\d+(?:\.\d+)?)\s*(?:km|公里)", text)
    if radius is not None:
        radius = radius * 1000
    if radius is None:
        radius = _first_number(r"(\d+)\s*米", text)

    cook_time = _first_number(r"(\d+)\s*分钟", text)

    cuisine = next((item for item in CUISINES if item in text), None)
    health_goals = [
        code for label, code in GOAL_CODE_MAP.items() if label in text
    ]
    avoid = []
    if "不要香菜" in text or "不吃香菜" in text:
        avoid.append("no_cilantro")
    if "花生" in text and ("不要" in text or "过敏" in text):
        health_goals.append("peanut_allergy")
    if "不辣" in text or "不要太辣" in text:
        health_goals.append("mild_spice")

    slots = {
        "budget_per_person": budget,
        "party_size": int(party_size) if party_size else None,
        "radius_m": int(radius) if radius else options.get("radius_m"),
        "max_cook_time_min": int(cook_time) if cook_time else None,
        "cuisine": cuisine,
        "health_goals": list(dict.fromkeys(health_goals)),
        "avoid": avoid,
        "max_recipes": int(options.get("max_recipes", 5)),
        "max_restaurants": int(options.get("max_restaurants", 5)),
        "include_content": bool(options.get("include_content", True)),
        "force_refresh": bool(options.get("force_refresh", False)),
        "scene": client_context.get("scene"),
    }

    if intent == "recipe":
        summary = "识别为在家做饭场景，优先检索食谱。"
    elif intent == "restaurant":
        summary = "识别为到店用餐场景，优先检索附近餐馆。"
    else:
        summary = "识别为双场景需求，将同时给出在家食谱和附近餐馆两组结果。"

    return IntentResult(
        intent=intent,
        confidence=confidence,
        slots=slots,
        decision_summary=summary,
    )
