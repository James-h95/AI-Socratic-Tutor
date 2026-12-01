from django.contrib import admin

from .models import Message, OutcomeAssessment, Session, Student

admin.site.register(Student)


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    fields = ["role", "status", "content", "created_at"]
    readonly_fields = ["created_at"]


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ["id", "student", "subtopic_id", "status", "updated_at"]
    inlines = [MessageInline]


@admin.register(OutcomeAssessment)
class OutcomeAssessmentAdmin(admin.ModelAdmin):
    list_display = ["session", "outcome_id", "level", "model_level", "attempt", "created_at"]
