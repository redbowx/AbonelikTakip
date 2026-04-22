from django.contrib import admin
from .models import SystemSetting, Announcement, SystemLog

@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'default_role']

@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ['title', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['title', 'content']

@admin.register(SystemLog)
class SystemLogAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'level', 'message', 'user', 'ip_address']
    list_filter = ['level', 'created_at']
    search_fields = ['message', 'detail']
    readonly_fields = ['created_at', 'ip_address']