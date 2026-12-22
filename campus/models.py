import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone

class Department(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True)
    head_name = models.CharField(max_length=120, blank=True)
    def __str__(self): return f"{self.name} ({self.code})"

class UserProfile(models.Model):
    ROLE_CHOICES = [
        ("admin", "Administrator"), ("student", "Student"), ("faculty", "Faculty"),
        ("technician", "Maintenance Technician"), ("staff", "Staff"),
    ]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="campus_profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="student")
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    phone = models.CharField(max_length=25, blank=True)
    def __str__(self): return f"{self.user.username} — {self.get_role_display()}"

class Student(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    student_id = models.CharField(max_length=30, unique=True)
    full_name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    year = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=20, choices=[("active","Active"),("inactive","Inactive")], default="active")
    def __str__(self): return f"{self.student_id} — {self.full_name}"

class Faculty(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    employee_id = models.CharField(max_length=30, unique=True)
    full_name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    designation = models.CharField(max_length=100, blank=True)
    def __str__(self): return self.full_name

class Course(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=150)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    faculty = models.ForeignKey(Faculty, null=True, blank=True, on_delete=models.SET_NULL)
    credits = models.PositiveSmallIntegerField(default=3)
    active = models.BooleanField(default=True)
    def __str__(self): return f"{self.code} — {self.name}"

class Building(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True)
    floors = models.PositiveSmallIntegerField(default=2)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    def __str__(self): return self.name

class Room(models.Model):
    TYPES = [("classroom","Classroom"),("laboratory","Laboratory"),("seminar","Seminar Hall"),("office","Office"),("auditorium","Auditorium")]
    STATUSES = [("available","Available"),("occupied","Occupied"),("reserved","Reserved"),("maintenance","Maintenance")]
    building = models.ForeignKey(Building, on_delete=models.PROTECT, related_name="rooms")
    room_number = models.CharField(max_length=20)
    name = models.CharField(max_length=120, blank=True)
    room_type = models.CharField(max_length=20, choices=TYPES, default="classroom")
    floor = models.PositiveSmallIntegerField(default=0)
    capacity = models.PositiveSmallIntegerField(default=40)
    status = models.CharField(max_length=20, choices=STATUSES, default="available")
    has_projector = models.BooleanField(default=False)
    has_ac = models.BooleanField(default=False)
    has_wifi = models.BooleanField(default=True)
    fan_count = models.PositiveSmallIntegerField(default=4)
    light_count = models.PositiveSmallIntegerField(default=6)
    computer_count = models.PositiveSmallIntegerField(default=0)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["building","room_number"], name="unique_room_per_building")]
        ordering = ["building__name","room_number"]
    def __str__(self): return f"{self.building.code} / {self.room_number}"

class ResourceCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    def __str__(self): return self.name

class Asset(models.Model):
    STATUSES = [("available","Available"),("allocated","Allocated"),("repair","Under Repair"),("damaged","Damaged"),("retired","Retired")]
    asset_tag = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=150)
    category = models.ForeignKey(ResourceCategory, null=True, blank=True, on_delete=models.SET_NULL)
    room = models.ForeignKey(Room, null=True, blank=True, on_delete=models.SET_NULL, related_name="assets")
    serial_number = models.CharField(max_length=100, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    purchase_date = models.DateField(null=True, blank=True)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUSES, default="available")
    warranty_until = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"{self.asset_tag} — {self.name}"

class ResourceAllocation(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="allocations")
    room = models.ForeignKey(Room, null=True, blank=True, on_delete=models.SET_NULL)
    allocated_to = models.CharField(max_length=150)
    allocated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="allocations_created")
    quantity = models.PositiveIntegerField(default=1)
    allocated_at = models.DateTimeField(default=timezone.now)
    returned_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    @property
    def is_active(self): return self.returned_at is None
    def __str__(self): return f"{self.asset} → {self.allocated_to}"

class MaintenanceRequest(models.Model):
    PRIORITIES = [("low","Low"),("medium","Medium"),("high","High"),("critical","Critical")]
    STATUSES = [("open","Open"),("assigned","Assigned"),("in_progress","In Progress"),("resolved","Resolved"),("closed","Closed")]
    CATEGORIES = [("electrical","Electrical"),("furniture","Furniture"),("computer","Computer / IT"),("network","Network"),("plumbing","Plumbing"),("ac","Air Conditioning"),("lab","Lab Equipment"),("other","Other")]
    ticket_number = models.CharField(max_length=24, unique=True, editable=False)
    title = models.CharField(max_length=180)
    description = models.TextField()
    category = models.CharField(max_length=20, choices=CATEGORIES, default="other")
    priority = models.CharField(max_length=12, choices=PRIORITIES, default="medium")
    status = models.CharField(max_length=20, choices=STATUSES, default="open")
    room = models.ForeignKey(Room, null=True, blank=True, on_delete=models.SET_NULL, related_name="maintenance_requests")
    asset = models.ForeignKey(Asset, null=True, blank=True, on_delete=models.SET_NULL, related_name="maintenance_requests")
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="reported_requests")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_requests")
    resolution_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    def save(self, *args, **kwargs):
        if not self.ticket_number:
            self.ticket_number = "AC-" + uuid.uuid4().hex[:8].upper()
        if self.status == "resolved" and not self.resolved_at:
            self.resolved_at = timezone.now()
        super().save(*args, **kwargs)
    def __str__(self): return f"{self.ticket_number} — {self.title}"

class MaintenanceRecord(models.Model):
    request = models.ForeignKey(MaintenanceRequest, on_delete=models.CASCADE, related_name="records")
    technician = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    work_performed = models.TextField()
    parts_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    time_spent_hours = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    recorded_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"Work record for {self.request.ticket_number}"

class AcademicEvent(models.Model):
    title = models.CharField(max_length=150)
    event_date = models.DateField()
    event_type = models.CharField(max_length=40, default="Academic")
    description = models.TextField(blank=True)
    def __str__(self): return f"{self.title} ({self.event_date})"

class FeeTransaction(models.Model):
    STATUS = [("paid","Paid"),("pending","Pending"),("overdue","Overdue")]
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="fee_transactions")
    reference = models.CharField(max_length=30, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="pending")
    def __str__(self): return self.reference


class CalibrationRecord(models.Model):
    """Calibration history for laboratory instruments and measuring equipment."""
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="calibrations")
    calibrated_on = models.DateField()
    next_due_on = models.DateField(null=True, blank=True)
    certificate_number = models.CharField(max_length=80, blank=True)
    result = models.CharField(max_length=20, choices=[("passed","Passed"),("failed","Failed"),("conditional","Conditional")], default="passed")
    performed_by = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    def __str__(self): return f"{self.asset.asset_tag} calibration · {self.calibrated_on}"

class AuditLog(models.Model):
    """Basic trace of important administrative changes."""
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    object_type = models.CharField(max_length=80)
    object_id = models.CharField(max_length=40, blank=True)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
    def __str__(self): return f"{self.action} · {self.object_type} · {self.created_at:%Y-%m-%d %H:%M}"
