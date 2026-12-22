from django import forms
from .models import Asset, Faculty, MaintenanceRecord, MaintenanceRequest, ResourceAllocation, Room, Student


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if not isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-control"


class ClassroomForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Room
        fields = [
            "building", "room_number", "name", "floor", "capacity",
            "status", "has_projector", "fan_count", "light_count",
            "has_ac", "has_wifi", "department",
        ]
        labels = {
            "status": "Classroom Availability",
            "has_projector": "Projector Installed",
            "fan_count": "Number of Fans",
            "light_count": "Number of Lights",
            "has_ac": "Air Conditioning",
            "has_wifi": "Campus Wi-Fi",
        }


class LabForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Room
        fields = [
            "building", "room_number", "name", "floor", "capacity",
            "status", "computer_count", "has_projector", "fan_count",
            "light_count", "has_ac", "has_wifi", "department",
        ]
        labels = {
            "status": "Lab Availability",
            "computer_count": "Number of Computers",
            "has_projector": "Projector Installed",
            "fan_count": "Number of Fans",
            "light_count": "Number of Lights",
            "has_ac": "Air Conditioning",
            "has_wifi": "Campus Wi-Fi",
        }


class MaintenanceRequestForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = MaintenanceRequest
        fields = ["title", "description", "category", "priority", "room", "asset"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class MaintenanceRecordForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = MaintenanceRecord
        fields = ["work_performed", "parts_cost", "time_spent_hours"]
        widgets = {"work_performed": forms.Textarea(attrs={"rows": 3})}


class AssetForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Asset
        fields = [
            "asset_tag", "name", "category", "room", "serial_number",
            "quantity", "purchase_cost", "status", "notes",
        ]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class ResourceAllocationForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ResourceAllocation
        fields = ["asset", "room", "allocated_to", "quantity", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class FacultyForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Faculty
        fields = ["employee_id", "full_name", "email", "department", "designation", "user"]
        labels = {
            "user": "Linked Login Account (for Assigned Complaints)",
        }


class StudentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Student
        fields = ["student_id", "full_name", "email", "department", "year", "status", "user"]
        labels = {
            "user": "Linked Login Account (for Complaint Tracking)",
        }
