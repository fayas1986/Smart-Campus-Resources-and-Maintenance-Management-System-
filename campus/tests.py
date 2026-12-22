from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    Asset, AuditLog, Building, MaintenanceRequest,
    ResourceAllocation, ResourceCategory, Room, UserProfile,
)


class CampusAuditFixesTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser("test_admin", "admin@test.edu", "AdminPass123!")
        self.student1 = User.objects.create_user("test_stu1", "s1@test.edu", "Pass12345!")
        self.student2 = User.objects.create_user("test_stu2", "s2@test.edu", "Pass12345!")
        UserProfile.objects.create(user=self.student1, role="student")
        UserProfile.objects.create(user=self.student2, role="student")

        self.building = Building.objects.create(name="Test Block", code="TB", floors=2)
        self.room = Room.objects.create(building=self.building, room_number="101", room_type="classroom")
        self.category = ResourceCategory.objects.create(name="IT")
        self.asset = Asset.objects.create(
            asset_tag="TST-01", name="Test Laptop", category=self.category,
            room=self.room, quantity=10, status="available",
        )
        self.other_ticket = MaintenanceRequest.objects.create(
            title="Student 2 Ticket", description="Broken light",
            category="electrical", room=self.room, reported_by=self.student2,
        )
        self.own_ticket = MaintenanceRequest.objects.create(
            title="Student 1 Ticket", description="Broken fan",
            category="electrical", room=self.room, reported_by=self.student1,
        )

    def test_records_rbac_blocks_student_from_admin_sections(self):
        self.client.force_login(self.student1)
        for sec in ("allocations", "damaged", "courses", "my_tasks"):
            resp = self.client.get(reverse("records", args=[sec]))
            self.assertEqual(resp.status_code, 302)

        self.client.force_login(self.admin)
        resp = self.client.get(reverse("records", args=["allocations"]))
        self.assertEqual(resp.status_code, 200)

    def test_maintenance_detail_idor_blocks_other_student(self):
        self.client.force_login(self.student1)
        resp_other = self.client.get(reverse("maintenance_detail", args=[self.other_ticket.pk]))
        self.assertEqual(resp_other.status_code, 302)

        resp_own = self.client.get(reverse("maintenance_detail", args=[self.own_ticket.pk]))
        self.assertEqual(resp_own.status_code, 200)

    def test_allocation_validates_available_quantity(self):
        self.client.force_login(self.admin)
        # Over-allocation (15 > 10) must be rejected
        self.client.post(reverse("create_allocation"), {
            "asset": self.asset.pk,
            "room": self.room.pk,
            "allocated_to": "Lab A",
            "quantity": 15,
            "notes": "",
        })
        self.assertEqual(ResourceAllocation.objects.count(), 0)

        # Partial allocation (4 of 10) keeps status available
        resp = self.client.post(reverse("create_allocation"), {
            "asset": self.asset.pk,
            "room": self.room.pk,
            "allocated_to": "Lab A",
            "quantity": 4,
            "notes": "",
        })
        self.assertEqual(resp.status_code, 302)
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "available")

        # Remaining allocation (6 of 10) marks asset allocated
        self.client.post(reverse("create_allocation"), {
            "asset": self.asset.pk,
            "room": self.room.pk,
            "allocated_to": "Lab B",
            "quantity": 6,
            "notes": "",
        })
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, "allocated")

    def test_classroom_deletion_creates_audit_log(self):
        self.client.force_login(self.admin)
        room_id = str(self.room.pk)
        resp = self.client.post(reverse("classroom_delete", args=[self.room.pk]))
        self.assertEqual(resp.status_code, 302)
        log = AuditLog.objects.filter(action="DELETE_ROOM", object_id=room_id).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.actor, self.admin)
