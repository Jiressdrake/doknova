from django.contrib import admin

from apps.core.admin_site import doknova_admin_site

from .models import CallSession, Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("sender", "content", "created_at", "read_at")
    can_delete = False


@admin.register(Conversation, site=doknova_admin_site)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("patient", "professional", "created_at")
    search_fields = ("patient__user__email", "professional__user__email")
    inlines = [MessageInline]


@admin.register(CallSession, site=doknova_admin_site)
class CallSessionAdmin(admin.ModelAdmin):
    list_display = ("conversation", "initiator", "status", "started_at", "ended_at")
    list_filter = ("status",)
    readonly_fields = ("room_token",)
