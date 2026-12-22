import json
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.forms.models import model_to_dict

from .models import (
    AcademicEvent, Asset, AuditLog, Building, CalibrationRecord,
    Course, Department, Faculty, FeeTransaction, MaintenanceRecord,
    MaintenanceRequest, ResourceAllocation, Room, Student,
)

TRACKED_MODELS = (
    Room, Asset, Student, Faculty, Course, Department, Building,
    MaintenanceRequest, MaintenanceRecord, ResourceAllocation,
    AcademicEvent, FeeTransaction, CalibrationRecord,
)


@receiver(post_delete)
def log_deleted_record(sender, instance, **kwargs):
    if sender not in TRACKED_MODELS:
        return
    try:
        snapshot = model_to_dict(instance)
        details = json.dumps(snapshot, default=str)
    except Exception:
        details = str(instance)
    AuditLog.objects.create(
        actor=None,
        action=f"DELETE_{sender.__name__.upper()}",
        object_type=sender.__name__,
        object_id=str(getattr(instance, "pk", "")),
        details=f"{instance} | {details}",
    )


@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    AuditLog.objects.create(
        actor=user,
        action="USER_LOGIN",
        object_type="User",
        object_id=str(user.pk),
        details=f"{user.username} signed in",
    )


@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    if user:
        AuditLog.objects.create(
            actor=user,
            action="USER_LOGOUT",
            object_type="User",
            object_id=str(user.pk),
            details=f"{user.username} signed out",
        )
