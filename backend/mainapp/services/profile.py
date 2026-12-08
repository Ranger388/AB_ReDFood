from mainapp.models import UserProfile


def ensure_profile(user) -> UserProfile:
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={
            "nickname": user.first_name or user.username,
            "city": "杭州",
            "lat": 30.2084,
            "lng": 120.2115,
            "budget_per_person": 80,
            "budget_level": "medium",
            "spice_level": "mild",
            "cuisines": ["川菜", "家常菜"],
            "cooking_skill": "intermediate",
            "household_size": 2,
            "default_radius_m": 3000,
            "health_goals": [],
        },
    )
    return profile
