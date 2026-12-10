from django.contrib import admin
from .models import AlumniRecord, ArchivedReportCard, SchoolArchiveDocument


@admin.register(SchoolArchiveDocument)
class SchoolArchiveDocumentAdmin(admin.ModelAdmin):
    list_display = ('reference_code', 'title', 'category', 'academic_year', 'created_at')
    list_filter = ('category', 'academic_year')
    search_fields = ('reference_code', 'title')


@admin.register(AlumniRecord)
class AlumniRecordAdmin(admin.ModelAdmin):
    list_display = ('registration_number', 'student_name', 'last_class', 'exit_year', 'final_decision', 'verification_code')
    list_filter = ('exit_year', 'final_decision')
    search_fields = ('registration_number', 'student_name', 'verification_code')


@admin.register(ArchivedReportCard)
class ArchivedReportCardAdmin(admin.ModelAdmin):
    list_display = ('alumni', 'academic_year', 'class_name', 'term', 'average', 'rank')
    list_filter = ('academic_year', 'term')
    search_fields = ('alumni__student_name', 'alumni__registration_number')

