from django.contrib import admin

from .models import (
    CanonicalExercise,
    Equipment,
    Exercise,
    Goal,
    Session,
    Set,
)

admin.site.register(Session)
admin.site.register(Exercise)
admin.site.register(Set)
admin.site.register(CanonicalExercise)
admin.site.register(Goal)
admin.site.register(Equipment)
