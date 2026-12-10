from django.contrib import admin
from .models import AttendanceLog, AttendanceScheduleRule, PointeuseDevice


@admin.register(PointeuseDevice)
class PointeuseDeviceAdmin(admin.ModelAdmin):
    list_display = ('name', 'brand', 'connection_type', 'ip_address', 'port', 'is_active', 'last_sync')
    list_filter = ('connection_type', 'is_active')
    search_fields = ('name', 'ip_address')


@admin.register(AttendanceScheduleRule)
class AttendanceScheduleRuleAdmin(admin.ModelAdmin):
    list_display = ('role', 'expected_arrival', 'expected_departure', 'grace_minutes')


@admin.register(AttendanceLog)
class AttendanceLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'badge_id', 'user', 'punch_type', 'status', 'source', 'device')
    list_filter = ('status', 'punch_type', 'source')
    search_fields = ('badge_id', 'user__username', 'user__first_name', 'user__last_name')

