from django.contrib import admin

from .models import (
    Allergen,
    ContentLink,
    Conversation,
    HealthConstraint,
    Ingredient,
    Interaction,
    Message,
    Recipe,
    RecommendationSession,
    Restaurant,
    RestaurantState,
    RoutePlan,
    UserProfile,
)

admin.site.register(UserProfile)
admin.site.register(HealthConstraint)
admin.site.register(Recipe)
admin.site.register(Ingredient)
admin.site.register(Allergen)
admin.site.register(Restaurant)
admin.site.register(Conversation)
admin.site.register(Message)
admin.site.register(RecommendationSession)
admin.site.register(Interaction)
admin.site.register(RestaurantState)
admin.site.register(ContentLink)
admin.site.register(RoutePlan)
