DISCLAIMER = "仅作日常饮食参考，不替代医生或营养师建议。"


def decision_summary(intent: str, recipe_count: int, restaurant_count: int) -> str:
    if intent == "recipe":
        return f"按时间、画像和健康约束筛选后，保留 {recipe_count} 道食谱。"
    if intent == "restaurant":
        return f"按距离、预算和营业状态筛选后，保留 {restaurant_count} 家餐馆。"
    return (
        f"同时给出 {recipe_count} 道在家做的食谱和 "
        f"{restaurant_count} 家附近餐馆，便于比较。"
    )


def recipe_reason(recipe, profile, constraints) -> str:
    parts = []
    if recipe.cuisine and recipe.cuisine in (profile.cuisines or []):
        parts.append(f"符合你偏好的{recipe.cuisine}")
    if recipe.cook_time_min:
        parts.append(f"{recipe.cook_time_min} 分钟可完成")
    nutrition = getattr(recipe, "nutrition", None)
    if nutrition and nutrition.protein_g:
        parts.append(f"蛋白质约 {nutrition.protein_g:g} g")
    hard_codes = [
        constraint.code
        for constraint in constraints
        if constraint.active and constraint.severity == "hard"
    ]
    if hard_codes:
        parts.append(f"已在候选阶段执行 {len(hard_codes)} 项硬约束过滤")
    if not parts:
        parts.append("与本次口味和时间条件较匹配")
    return "；".join(parts) + "。"


def restaurant_reason(restaurant, distance_m: int, budget: float | None) -> str:
    parts = []
    if distance_m < 1000:
        parts.append(f"距你约 {distance_m} 米")
    else:
        parts.append(f"距你约 {distance_m / 1000:.1f} km")
    if restaurant.avg_cost is not None:
        cost = float(restaurant.avg_cost)
        if budget is not None and abs(cost - budget) <= max(15, budget * 0.25):
            parts.append(f"人均 {cost:g} 元接近预算")
        else:
            parts.append(f"人均 {cost:g} 元")
    if restaurant.business_status == "open":
        parts.append("当前营业中")
    elif restaurant.business_status == "unknown":
        parts.append("营业状态未知")
    if "四人桌" in " ".join(restaurant.tags):
        parts.append("有四人桌")
    return "，".join(parts) + "。"


def stream_tokens(text: str, *, chunk_size: int = 12) -> list[str]:
    chunks = []
    for index in range(0, len(text), chunk_size):
        chunks.append(text[index : index + chunk_size])
    return chunks
