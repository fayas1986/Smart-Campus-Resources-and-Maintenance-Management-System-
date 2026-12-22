from django.contrib import admin
from .models import *
admin.site.site_header = "Academia Connect Administration"
admin.site.site_title = "Academia Connect"
admin.site.index_title = "Campus operations"

@admin.register(MaintenanceRequest)
class MaintenanceRequestAdmin(admin.ModelAdmin):
    list_display = ("ticket_number","title","room","priority","status","assigned_to","created_at")
    list_filter = ("status","priority","category","created_at")
    search_fields = ("ticket_number","title","description")
    readonly_fields = ("ticket_number","created_at","updated_at","resolved_at")

@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ("asset_tag","name","category","room","quantity","status")
    list_filter = ("status","category")
    search_fields = ("asset_tag","name","serial_number")

for model in [Department, UserProfile, Student, Faculty, Course, Building, Room, ResourceCategory,
              ResourceAllocation, MaintenanceRecord, AcademicEvent, FeeTransaction, CalibrationRecord, AuditLog]:
    admin.site.register(model)
