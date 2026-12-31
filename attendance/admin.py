from django.contrib import admin

from .models import AbsenceNote, Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'date', 'status', 'marked_by')
    list_editable = ('status',)
    list_filter = ('date', 'status', 'student__batch', 'student__class_subjects')
    list_select_related = ('student', 'marked_by')
    search_fields = ('student__s_name', 'student__s_id')
    autocomplete_fields = ('student',)
    exclude = ('marked_by',)
    date_hierarchy = 'date'

    def save_model(self, request, obj, form, change):
        obj.marked_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(AbsenceNote)
class AbsenceNoteAdmin(admin.ModelAdmin):
    list_display = ("student", "from_date", "to_date", "reason", "is_seen")
    list_filter = ("is_seen", "from_date")
    autocomplete_fields = ("student",)
    exclude = ("sent_by",)
