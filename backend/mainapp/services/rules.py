from mainapp.models import HealthConstraint

HARD_TYPES = {"allergy", "condition", "avoidance"}
GOAL_CODES = {"low_fat", "sugar_control", "low_purine", "low_sodium", "light_diet"}

AVOID_TERMS = {
    "cilantro": ["香菜", "芫荽"],
    "peanut": ["花生", "花生油", "花生酱"],
    "shellfish": ["虾", "蟹", "贝", "龙虾"],
    "beef": ["牛肉", "牛腩", "牛排"],
    "pork": ["猪肉", "五花肉", "排骨"],
}


def active_constraints(user):
    return HealthConstraint.objects.filter(user=user, active=True)


def constraint_codes(constraints) -> list[str]:
    return [constraint.code for constraint in constraints]


def _ingredient_terms(recipe_ingredient) -> list[str]:
    ingredient = recipe_ingredient.ingredient
    return [ingredient.name, *ingredient.aliases]


def _recipe_has_allergen(recipe, allergen_code: str) -> bool:
    for link in recipe.recipe_ingredients.all():
        if any(
            allergen.code == allergen_code
            for allergen in link.ingredient.allergens.all()
        ):
            return True
    return False


def _recipe_has_term(recipe, term_code: str) -> bool:
    terms = AVOID_TERMS.get(term_code, [term_code.replace("_", "")])
    for link in recipe.recipe_ingredients.all():
        text = " ".join(_ingredient_terms(link))
        if any(term in text for term in terms):
            return True
    return False


def recipe_violations(recipe, constraints) -> list[str]:
    violations: list[str] = []
    for constraint in constraints:
        if not constraint.active:
            continue
        if constraint.severity != "hard" and constraint.type not in HARD_TYPES:
            continue
        code = constraint.code
        if code.endswith("_allergy"):
            allergen_code = code.removesuffix("_allergy")
            if _recipe_has_allergen(recipe, allergen_code):
                violations.append(code)
        elif code.startswith("no_"):
            if _recipe_has_term(recipe, code[3:]):
                violations.append(code)
    return violations


def apply_hard_constraints(recipes, constraints):
    kept = []
    excluded = []
    active = [constraint for constraint in constraints if constraint.active]
    for recipe in recipes:
        violations = recipe_violations(recipe, active)
        if violations:
            excluded.append({"recipe": recipe, "violations": violations})
            continue
        kept.append(
            {
                "recipe": recipe,
                "hard_constraints_applied": [
                    constraint.code
                    for constraint in active
                    if constraint.severity == "hard"
                    or constraint.type in HARD_TYPES
                ],
                "excluded_ingredients": [],
            }
        )
    return kept, excluded


def _nutrition_score(nutrition, code: str) -> float:
    if nutrition is None:
        return 0.5
    if code == "low_fat":
        value = nutrition.fat_g
        return 1.0 if value is None else max(0.0, min(1.0, 1.0 - value / 30.0))
    if code == "sugar_control":
        value = nutrition.sugar_g
        return 1.0 if value is None else max(0.0, min(1.0, 1.0 - value / 20.0))
    if code == "low_purine":
        value = nutrition.purine_mg
        return 1.0 if value is None else max(0.0, min(1.0, 1.0 - value / 200.0))
    if code == "low_sodium":
        value = nutrition.sodium_mg
        return 1.0 if value is None else max(0.0, min(1.0, 1.0 - value / 1500.0))
    if code == "light_diet":
        fat = nutrition.fat_g or 0
        sodium = nutrition.sodium_mg or 0
        return max(0.0, min(1.0, 1.0 - fat / 40.0 - sodium / 3000.0))
    return 0.5


def health_fit(recipe, goal_codes: list[str]) -> float:
    goals = [code for code in goal_codes if code in GOAL_CODES]
    if not goals:
        return 0.85
    nutrition = getattr(recipe, "nutrition", None)
    if nutrition is None:
        return 0.5
    values = [_nutrition_score(nutrition, code) for code in goals]
    return round(sum(values) / len(values), 4)


def constraint_check_payload(
    *,
    passed: bool,
    constraints,
    excluded_ingredients: list[str] | None = None,
) -> dict:
    applied = [
        constraint.code
        for constraint in constraints
        if constraint.active
        and (
            constraint.severity == "hard"
            or constraint.type in HARD_TYPES
            or constraint.code in GOAL_CODES
        )
    ]
    return {
        "passed": passed,
        "hard_constraints_applied": list(dict.fromkeys(applied)),
        "excluded_ingredients": excluded_ingredients or [],
    }
