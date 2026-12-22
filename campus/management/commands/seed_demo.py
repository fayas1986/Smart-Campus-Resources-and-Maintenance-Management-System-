from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from campus.models import (
    AcademicEvent, Asset, AuditLog, Building, CalibrationRecord,
    Course, Department, Faculty, FeeTransaction, MaintenanceRecord,
    MaintenanceRequest, ResourceAllocation, ResourceCategory, Room, Student,
    UserProfile,
)


class Command(BaseCommand):
    help = "Seed realistic demo data for Academia Connect dashboard."

    def handle(self, *args, **options):
        User = get_user_model()
        admin_user = User.objects.filter(is_superuser=True).first()
        today = timezone.localdate()

        # Role demo accounts (Student, Staff, Maintenance Technician)
        role_accounts = [
            ("student1", "Student@123", "Aarav", "Sharma", "student"),
            ("staff1", "Staff@123", "Sarah", "Evans", "faculty"),
            ("tech1", "Tech@123", "Ramesh", "Kumar", "technician"),
        ]
        role_users = {}
        for uname, pwd, fn, ln, r in role_accounts:
            u, created = User.objects.get_or_create(username=uname, defaults={"first_name": fn, "last_name": ln})
            if created:
                u.set_password(pwd)
                u.save()
            UserProfile.objects.get_or_create(user=u, defaults={"role": r})
            role_users[uname] = u

        # 1. Departments
        dept_specs = [
            ("Computer Science", "CS", "Dr. Sarah Evans"),
            ("Electronics & Comm.", "ECE", "Dr. Rajesh Nair"),
            ("Mechanical Eng.", "ME", "Dr. Alan Brooks"),
            ("Civil Engineering", "CE", "Dr. Priya Menon"),
            ("Business Admin.", "MBA", "Dr. Marcus Cole"),
        ]
        depts = {}
        for name, code, head in dept_specs:
            d, _ = Department.objects.get_or_create(
                code=code, defaults={"name": name, "head_name": head}
            )
            depts[code] = d

        # 2. Faculty
        faculty_specs = [
            ("FAC-101", "Dr. Sarah Evans", "sarah.evans@academia.edu", "CS", "Professor & Dean"),
            ("FAC-102", "Dr. Rajesh Nair", "rajesh.nair@academia.edu", "ECE", "Associate Professor"),
            ("FAC-103", "Dr. Alan Brooks", "alan.brooks@academia.edu", "ME", "Professor"),
            ("FAC-104", "Dr. Priya Menon", "priya.menon@academia.edu", "CE", "Assistant Professor"),
            ("FAC-105", "Dr. Marcus Cole", "marcus.cole@academia.edu", "MBA", "Professor"),
            ("FAC-106", "Prof. Elena Rostova", "elena.r@academia.edu", "CS", "Assistant Professor"),
            ("FAC-107", "Prof. David Kim", "david.kim@academia.edu", "ECE", "Lecturer"),
            ("FAC-108", "Prof. Ananya Rao", "ananya.rao@academia.edu", "CS", "Associate Professor"),
        ]
        faculties = []
        for eid, fname, email, dcode, desig in faculty_specs:
            f, _ = Faculty.objects.get_or_create(
                employee_id=eid,
                defaults={
                    "full_name": fname,
                    "email": email,
                    "department": depts[dcode],
                    "designation": desig,
                },
            )
            faculties.append(f)

        # 3. Students
        student_names = [
            "Aarav Sharma", "Maya Lin", "Liam O'Connor", "Zara Patel", "Noah Kim",
            "Sofia Alvarez", "Ethan Hunt", "Diya Verma", "Lucas Meyer", "Aisha Khan",
            "Oliver Grant", "Neha Kapoor", "Daniel Park", "Chloe Bennett", "Rohan Das",
            "Hannah Abbott", "Kabir Joshi", "Emma Watson", "Arjun Mehta", "Grace Lee",
            "Siddharth Roy", "Olivia Chen", "Vikram Singh", "Mia Torres",
        ]
        students = []
        dept_keys = list(depts.keys())
        for idx, sname in enumerate(student_names, start=1):
            sid = f"STU-2026-{idx:03d}"
            dcode = dept_keys[(idx - 1) % len(dept_keys)]
            s, _ = Student.objects.get_or_create(
                student_id=sid,
                defaults={
                    "full_name": sname,
                    "email": f"student{idx}@academia.edu",
                    "department": depts[dcode],
                    "year": ((idx - 1) % 4) + 1,
                    "status": "active" if idx <= 22 else "inactive",
                },
            )
            students.append(s)

        # 4. Courses
        course_specs = [
            ("CS101", "Data Structures & Algorithms", "CS", 0, 4),
            ("CS204", "Database Management Systems", "CS", 5, 4),
            ("CS310", "Operating Systems", "CS", 7, 3),
            ("ECE102", "Digital Logic Design", "ECE", 1, 3),
            ("ECE215", "Embedded Systems", "ECE", 6, 4),
            ("ME105", "Thermodynamics", "ME", 2, 3),
            ("ME220", "Fluid Mechanics", "ME", 2, 4),
            ("CE108", "Structural Analysis", "CE", 3, 4),
            ("MBA101", "Managerial Economics", "MBA", 4, 3),
            ("MBA205", "Operations & Supply Chain", "MBA", 4, 3),
        ]
        for code, name, dcode, f_idx, credits in course_specs:
            Course.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "department": depts[dcode],
                    "faculty": faculties[f_idx],
                    "credits": credits,
                    "active": True,
                },
            )

        # 5. Buildings & Rooms
        b1, _ = Building.objects.get_or_create(code="MAB", defaults={"name": "Main Academic Block", "floors": 4, "department": depts["CS"]})
        b2, _ = Building.objects.get_or_create(code="SEB", defaults={"name": "Science & Engineering Block", "floors": 3, "department": depts["ECE"]})
        b3, _ = Building.objects.get_or_create(code="INC", defaults={"name": "Innovation Center", "floors": 2, "department": depts["MBA"]})

        room_specs = [
            (b1, "101", "Lecture Hall A", "classroom", 1, 60, "available", True, True),
            (b1, "102", "Lecture Hall B", "classroom", 1, 60, "occupied", True, True),
            (b1, "201", "CS Lab 1", "laboratory", 2, 40, "available", True, True),
            (b1, "202", "CS Lab 2", "laboratory", 2, 40, "maintenance", True, True),
            (b1, "301", "Seminar Room 301", "seminar", 3, 35, "available", True, True),
            (b2, "101", "Electronics Lab", "laboratory", 1, 30, "available", False, True),
            (b2, "102", "Robotics Lab", "laboratory", 1, 25, "occupied", True, True),
            (b2, "201", "Mechanics Hall", "classroom", 2, 50, "available", True, False),
            (b2, "205", "CAD Studio", "laboratory", 2, 35, "reserved", True, True),
            (b3, "101", "Main Auditorium", "auditorium", 1, 200, "available", True, True),
            (b3, "201", "Executive Seminar", "seminar", 2, 45, "available", True, True),
            (b3, "202", "Faculty Lounge", "office", 2, 20, "occupied", False, True),
        ]
        rooms = []
        for bld, num, rname, rtype, fl, cap, st, proj, ac in room_specs:
            r, _ = Room.objects.get_or_create(
                building=bld,
                room_number=num,
                defaults={
                    "name": rname,
                    "room_type": rtype,
                    "floor": fl,
                    "capacity": cap,
                    "status": st,
                    "has_projector": proj,
                    "has_ac": ac,
                    "has_wifi": True,
                    "fan_count": 6 if rtype == "classroom" else 4,
                    "light_count": 10 if rtype == "classroom" else 8,
                    "computer_count": 40 if rtype == "laboratory" else 1,
                    "department": bld.department,
                },
            )
            rooms.append(r)

        # 6. Categories & Assets
        cats = {}
        for cname in ["IT & Computing", "Lab Equipment", "Audio-Visual", "Furniture & HVAC"]:
            c, _ = ResourceCategory.objects.get_or_create(name=cname)
            cats[cname] = c

        asset_specs = [
            ("AST-1001", "Dell OptiPlex Workstations", "IT & Computing", 2, 40, Decimal("62000.00"), "allocated"),
            ("AST-1002", "Epson 4K Laser Projector", "Audio-Visual", 0, 2, Decimal("145000.00"), "allocated"),
            ("AST-1003", "Keysight Digital Oscilloscope", "Lab Equipment", 5, 12, Decimal("85000.00"), "available"),
            ("AST-1004", "Cisco Catalyst 9200 Switch", "IT & Computing", 3, 4, Decimal("110000.00"), "repair"),
            ("AST-1005", "Daikin Split AC Unit 2T", "Furniture & HVAC", 1, 6, Decimal("54000.00"), "available"),
            ("AST-1006", "3D Printer Prusa MK4", "Lab Equipment", 6, 3, Decimal("95000.00"), "allocated"),
            ("AST-1007", "Auditorium PA Sound System", "Audio-Visual", 9, 1, Decimal("210000.00"), "available"),
            ("AST-1008", "Ergonomic Lab Chairs", "Furniture & HVAC", 2, 40, Decimal("6500.00"), "allocated"),
            ("AST-1009", "Ceiling Fan Unit (Hall B)", "Furniture & HVAC", 1, 2, Decimal("3200.00"), "damaged"),
        ]
        assets = []
        for tag, aname, cat_name, r_idx, qty, cost, st in asset_specs:
            a, _ = Asset.objects.get_or_create(
                asset_tag=tag,
                defaults={
                    "name": aname,
                    "category": cats[cat_name],
                    "room": rooms[r_idx],
                    "quantity": qty,
                    "purchase_date": today - timedelta(days=180),
                    "purchase_cost": cost,
                    "status": st,
                },
            )
            assets.append(a)

        # 7. Resource Allocations
        if not ResourceAllocation.objects.exists():
            ResourceAllocation.objects.create(asset=assets[0], room=rooms[2], allocated_to="CS Lab 1", allocated_by=admin_user, quantity=40)
            ResourceAllocation.objects.create(asset=assets[1], room=rooms[0], allocated_to="Lecture Hall A", allocated_by=admin_user, quantity=1)
            ResourceAllocation.objects.create(asset=assets[5], room=rooms[6], allocated_to="Robotics Club", allocated_by=admin_user, quantity=2)

        # 8. Maintenance Requests & Records
        if not MaintenanceRequest.objects.exists():
            req_specs = [
                ("AC unit not cooling in Lecture Hall B", "Temperature stays above 28C during afternoon lectures.", "ac", "high", "open", rooms[1], assets[4]),
                ("Core network switch packet loss in CS Lab 2", "Intermittent drops affecting lab exams.", "network", "critical", "in_progress", rooms[3], assets[3]),
                ("Projector HDMI port loose", "Display flickers when laptop is connected.", "computer", "medium", "assigned", rooms[0], assets[1]),
                ("Lab oscilloscope probe replacement", "Two channels require recalibrated probes.", "lab", "low", "open", rooms[5], assets[2]),
                ("Auditorium microphone battery dock", "Docking station not charging wireless mics.", "electrical", "medium", "resolved", rooms[9], assets[6]),
                ("Broken chair armrests in CS Lab 1", "Three chairs need armrest bolts tightened.", "furniture", "low", "closed", rooms[2], assets[7]),
            ]
            for title, desc, cat, prio, st, rm, ast in req_specs:
                mr = MaintenanceRequest.objects.create(
                    title=title,
                    description=desc,
                    category=cat,
                    priority=prio,
                    status=st,
                    room=rm,
                    asset=ast,
                    reported_by=admin_user,
                    assigned_to=admin_user if st in ("assigned", "in_progress", "resolved") else None,
                )
                if st in ("resolved", "closed"):
                    MaintenanceRecord.objects.create(
                        request=mr,
                        technician=admin_user,
                        work_performed="Inspected hardware, replaced faulty connector, and tested.",
                        parts_cost=Decimal("1250.00"),
                        time_spent_hours=Decimal("1.50"),
                    )

        # 9. Fee Transactions
        if not FeeTransaction.objects.exists():
            fee_specs = [
                (0, "FEE-2026-001", Decimal("185000.00"), today - timedelta(days=12), "paid"),
                (1, "FEE-2026-002", Decimal("185000.00"), today - timedelta(days=10), "paid"),
                (2, "FEE-2026-003", Decimal("185000.00"), today - timedelta(days=8), "paid"),
                (3, "FEE-2026-004", Decimal("95000.00"), today - timedelta(days=5), "paid"),
                (4, "FEE-2026-005", Decimal("120000.00"), None, "pending"),
                (5, "FEE-2026-006", Decimal("95000.00"), None, "pending"),
                (6, "FEE-2026-007", Decimal("65000.00"), None, "overdue"),
                (7, "FEE-2026-008", Decimal("185000.00"), today - timedelta(days=2), "paid"),
            ]
            for s_idx, ref, amt, paid_on, st in fee_specs:
                FeeTransaction.objects.create(
                    student=students[s_idx],
                    reference=ref,
                    amount=amt,
                    paid_on=paid_on,
                    status=st,
                )

        # 10. Academic Events (upcoming from today)
        if not AcademicEvent.objects.exists():
            event_specs = [
                ("Midterm Examinations", today + timedelta(days=3), "Exam", "Fall semester midterm evaluations."),
                ("AI & Smart Campus Seminar", today + timedelta(days=6), "Seminar", "Keynote in Main Auditorium."),
                ("Winter Academic Break", today + timedelta(days=10), "Holiday", "Campus administrative offices open."),
                ("Robotics & IoT Workshop", today + timedelta(days=14), "Workshop", "Hands-on session in Robotics Lab."),
            ]
            for etitle, edate, etype, edesc in event_specs:
                AcademicEvent.objects.create(
                    title=etitle, event_date=edate, event_type=etype, description=edesc
                )

        # 11. Calibration & AuditLog
        if not CalibrationRecord.objects.exists():
            CalibrationRecord.objects.create(
                asset=assets[2],
                calibrated_on=today - timedelta(days=45),
                next_due_on=today + timedelta(days=320),
                certificate_number="CAL-2026-8841",
                result="passed",
                performed_by="National Metrology Lab",
            )
        if not AuditLog.objects.exists():
            AuditLog.objects.create(
                actor=admin_user,
                action="SEED_DEMO",
                object_type="System",
                details="Populated initial campus demo records.",
            )

        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))
