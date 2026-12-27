from django.contrib import admin

from .models import MAX_OPTIONS, MIN_OPTIONS, Comment, Option, Poll


class OptionInline(admin.TabularInline):
    model = Option
    extra = 0
    min_num = MIN_OPTIONS
    max_num = MAX_OPTIONS
    validate_min = True
    validate_max = True


@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ("question", "owner", "created_at")
    list_select_related = ("owner",)
    search_fields = ("question", "owner__username")
    autocomplete_fields = ("owner",)
    inlines = [OptionInline]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("__str__", "user", "poll", "created_at")
    list_select_related = ("user", "poll")
    search_fields = ("text", "user__username")
    autocomplete_fields = ("user", "poll")
