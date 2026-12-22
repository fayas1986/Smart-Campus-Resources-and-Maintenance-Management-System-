from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Count, Q, Sum, Value
from django.db.models.functions import Concat
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import AssetForm, ClassroomForm, FacultyForm, LabForm, MaintenanceRecordForm, MaintenanceRequestForm, ResourceAllocationForm, StudentForm
from .models import (
    AcademicEvent, Asset, AuditLog, Course, Faculty, FeeTransaction,
    MaintenanceRecord, MaintenanceRequest, ResourceAllocation, Room, Student,
)
from .rbac import get_user_role, require_roles


def _paginate(request, queryset, per_page=15):
    paginator = Paginator(queryset, per_page)
    page_obj = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return page_obj, params.urlencode()


@login_required
def campus_search(request):
    q = request.GET.get("q", "").strip()
    mod_filter = request.GET.get("type", "all")
    sort_by = request.GET.get("sort", "relevance")
    role = get_user_role(request.user)
    students = Student.objects.none()
    faculty = Faculty.objects.none()
    classrooms = Room.objects.none()
    labs = Room.objects.none()
    assets = Asset.objects.none()
    tickets = MaintenanceRequest.objects.none()

    if q:
        students = Student.objects.select_related("department").filter(
            Q(student_id__icontains=q) | Q(full_name__icontains=q) | Q(email__icontains=q)
        )
        faculty = Faculty.objects.select_related("department").filter(
            Q(employee_id__icontains=q) | Q(full_name__icontains=q) | Q(email__icontains=q) | Q(designation__icontains=q)
        )
        classrooms = Room.objects.select_related("building").annotate(
            full_code=Concat("building__code", Value("-"), "room_number")
        ).filter(room_type="classroom").filter(
            Q(full_code__icontains=q) | Q(room_number__icontains=q) | Q(name__icontains=q) | Q(building__name__icontains=q) | Q(building__code__icontains=q)
        )
        labs = Room.objects.select_related("building").annotate(
            full_code=Concat("building__code", Value("-"), "room_number")
        ).filter(room_type="laboratory").filter(
            Q(full_code__icontains=q) | Q(room_number__icontains=q) | Q(name__icontains=q) | Q(building__name__icontains=q) | Q(building__code__icontains=q)
        )
        assets = Asset.objects.select_related("category", "room").filter(
            Q(asset_tag__icontains=q) | Q(name__icontains=q) | Q(serial_number__icontains=q) | Q(category__name__icontains=q)
        )
        ticket_qs = MaintenanceRequest.objects.select_related("room", "asset").filter(
            Q(ticket_number__icontains=q) | Q(title__icontains=q) | Q(description__icontains=q) | Q(category__icontains=q)
        )
        if role in ("student", "staff"):
            ticket_qs = ticket_qs.filter(reported_by=request.user)
        elif role == "faculty":
            ticket_qs = ticket_qs.filter(Q(reported_by=request.user) | Q(assigned_to=request.user))
        tickets = ticket_qs

        if sort_by == "name":
            students = students.order_by("full_name")
            faculty = faculty.order_by("full_name")
            classrooms = classrooms.order_by("name", "room_number")
            labs = labs.order_by("name", "room_number")
            assets = assets.order_by("name")
            tickets = tickets.order_by("title")
        elif sort_by == "status":
            students = students.order_by("status")
            classrooms = classrooms.order_by("status")
            labs = labs.order_by("status")
            assets = assets.order_by("status")
            tickets = tickets.order_by("status")

        students = students[:25]
        faculty = faculty[:25]
        classrooms = classrooms[:25]
        labs = labs[:25]
        assets = assets[:25]
        tickets = tickets[:25]

    counts = {
        "classrooms": classrooms.count(),
        "labs": labs.count(),
        "assets": assets.count(),
        "tickets": tickets.count(),
        "students": students.count(),
        "faculty": faculty.count(),
    }
    total_hits = sum(counts.values())
    return render(request, "campus/search.html", {
        "q": q,
        "mod_filter": mod_filter,
        "sort_by": sort_by,
        "counts": counts,
        "total_hits": total_hits,
        "students": students if mod_filter in ("all", "students") else [],
        "faculty": faculty if mod_filter in ("all", "faculty") else [],
        "classrooms": classrooms if mod_filter in ("all", "classrooms") else [],
        "labs": labs if mod_filter in ("all", "labs") else [],
        "assets": assets if mod_filter in ("all", "assets") else [],
        "tickets": tickets if mod_filter in ("all", "tickets") else [],
    })


@login_required
def dashboard(request):
    today = timezone.localdate()
    role = get_user_role(request.user)
    req_qs = MaintenanceRequest.objects.select_related("room", "assigned_to").order_by("-created_at")
    if role == "technician":
        req_qs = req_qs.filter(assigned_to=request.user)
    elif role in ("student", "faculty", "staff"):
        req_qs = req_qs.filter(reported_by=request.user)

    with connection.cursor() as cur:
        cur.execute("""
            SELECT
                (SELECT COUNT(*) FROM campus_student WHERE status = 'active'),
                (SELECT COUNT(*) FROM campus_faculty),
                (SELECT COUNT(*) FROM campus_course WHERE active = 1),
                (SELECT COUNT(*) FROM campus_room),
                (SELECT COUNT(*) FROM campus_room WHERE status = 'available'),
                (SELECT COALESCE(SUM(quantity), 0) FROM campus_asset),
                (SELECT COUNT(*) FROM campus_asset WHERE status IN ('repair', 'damaged')),
                (SELECT COALESCE(SUM(amount), 0) FROM campus_feetransaction WHERE status = 'paid'),
                (SELECT COALESCE(SUM(amount), 0) FROM campus_feetransaction WHERE status = 'pending'),
                (SELECT COALESCE(SUM(amount), 0) FROM campus_feetransaction WHERE status = 'overdue')
        """)
        sc, fc, cc, rt, ra, at, ar, fp, fpn, fo = cur.fetchone()

    issue_statuses = list(MaintenanceRequest.objects.values("status").annotate(total=Count("id")))
    open_issues = sum(x["total"] for x in issue_statuses if x["status"] not in ("resolved", "closed"))

    context = {
        "user_role": role,
        "student_count": sc or 0,
        "faculty_count": fc or 0,
        "course_count": cc or 0,
        "open_issues": open_issues,
        "rooms_total": rt or 0,
        "rooms_available": ra or 0,
        "rooms_other": (rt or 0) - (ra or 0),
        "assets_total": at or 0,
        "assets_repair": ar or 0,
        "requests": req_qs[:6],
        "events": AcademicEvent.objects.filter(event_date__gte=today).order_by("event_date")[:5],
        "transactions": FeeTransaction.objects.select_related("student").order_by("-id")[:5],
        "room_types": Room.objects.values("room_type").annotate(total=Count("id")).order_by("room_type"),
        "issue_statuses": issue_statuses,
        "fee_paid": fp or 0,
        "fee_pending": fpn or 0,
        "fee_overdue": fo or 0,
    }
    return render(request, "campus/dashboard.html", context)


@login_required
def records(request, section):
    role = get_user_role(request.user)
    if section in ("allocations", "damaged", "courses") and role != "admin":
        messages.error(request, "Access denied: your role does not have permission for this section.")
        return redirect("dashboard")
    if section == "my_tasks" and role not in ("admin", "faculty", "technician"):
        messages.error(request, "Access denied: only staff and technicians have assigned tasks.")
        return redirect("dashboard")
    maint_qs = MaintenanceRequest.objects.select_related("room", "asset", "assigned_to", "reported_by").order_by("-created_at")
    if section == "my_tasks":
        maint_qs = maint_qs.filter(assigned_to=request.user)
    elif section == "maintenance" and role in ("student", "faculty", "staff"):
        maint_qs = maint_qs.filter(reported_by=request.user)

    configs = {
        "students": ("Students", Student.objects.select_related("department").all(), ["student_id", "full_name", "email", "department", "year", "status"]),
        "faculty": ("Faculty & Staff", Faculty.objects.select_related("department").all(), ["employee_id", "full_name", "email", "department", "designation"]),
        "courses": ("Academics & Courses", Course.objects.select_related("department", "faculty").all(), ["code", "name", "department", "faculty", "credits", "active"]),
        "rooms": ("All Rooms", Room.objects.select_related("building", "department").all(), ["room_number", "name", "building", "room_type", "capacity", "status"]),
        "classrooms": ("Classrooms", Room.objects.select_related("building").filter(room_type="classroom"), ["room_number", "name", "building", "capacity", "has_projector", "fan_count", "light_count", "status"]),
        "labs": ("Laboratories", Room.objects.select_related("building").filter(room_type="laboratory"), ["room_number", "name", "building", "capacity", "computer_count", "fan_count", "light_count", "status"]),
        "assets": ("Resources & Equipment", Asset.objects.select_related("category", "room").all(), ["asset_tag", "name", "category", "room", "quantity", "status"]),
        "damaged": ("Damaged & Under-Repair Equipment", Asset.objects.select_related("category", "room").filter(status__in=["repair", "damaged"]), ["asset_tag", "name", "category", "room", "quantity", "status"]),
        "maintenance": ("Maintenance Requests", maint_qs, ["ticket_number", "title", "category", "room", "priority", "status", "assigned_to"]),
        "my_tasks": ("My Assigned Maintenance Tasks", maint_qs, ["ticket_number", "title", "category", "room", "priority", "status", "created_at"]),
        "allocations": ("Resource Allocations", ResourceAllocation.objects.select_related("asset", "room").order_by("-allocated_at"), ["asset", "allocated_to", "room", "quantity", "allocated_at", "returned_at"]),
        "events": ("Academic Calendar", AcademicEvent.objects.order_by("event_date"), ["title", "event_date", "event_type", "description"]),
    }
    if section not in configs:
        messages.error(request, "That section does not exist.")
        return redirect("dashboard")
    title, queryset, fields = configs[section]
    page_obj, page_qs = _paginate(request, queryset, per_page=15)
    return render(request, "campus/records.html", {
        "section": section, "title": title, "rows": page_obj, "page_obj": page_obj,
        "page_qs": page_qs, "fields": fields, "user_role": role,
    })


@login_required
def classroom_list(request):
    role = get_user_role(request.user)
    status_filter = request.GET.get("status", "")
    base_qs = Room.objects.select_related("building", "department").filter(room_type="classroom")
    agg = base_qs.aggregate(
        total=Count("id"),
        available=Count("id", filter=Q(status="available")),
        occupied=Count("id", filter=Q(status__in=["occupied", "reserved"])),
        maintenance=Count("id", filter=Q(status="maintenance")),
        projectors=Count("id", filter=Q(has_projector=True)),
        fans=Sum("fan_count"),
        lights=Sum("light_count"),
    )
    qs = base_qs.filter(status=status_filter) if status_filter in dict(Room.STATUSES) else base_qs
    page_obj, page_qs = _paginate(request, qs, per_page=10)

    return render(request, "campus/classrooms.html", {
        "classrooms": page_obj,
        "page_obj": page_obj,
        "page_qs": page_qs,
        "status_filter": status_filter,
        "statuses": Room.STATUSES,
        "total_classrooms": agg["total"] or 0,
        "available_count": agg["available"] or 0,
        "occupied_count": agg["occupied"] or 0,
        "maintenance_count": agg["maintenance"] or 0,
        "projector_count": agg["projectors"] or 0,
        "total_fans": agg["fans"] or 0,
        "total_lights": agg["lights"] or 0,
        "user_role": role,
    })


@login_required
def classroom_detail(request, pk):
    room = get_object_or_404(Room.objects.select_related("building", "department"), pk=pk, room_type="classroom")
    role = get_user_role(request.user)
    if request.method == "POST" and role == "admin":
        new_status = request.POST.get("status")
        if new_status in dict(Room.STATUSES):
            room.status = new_status
            room.save(update_fields=["status"])
            AuditLog.objects.create(actor=request.user, action="UPDATE_CLASSROOM_STATUS", object_type="Room", object_id=str(room.pk), details=f"{room} -> {new_status}")
            messages.success(request, f"Availability updated to {room.get_status_display()}.")
            return redirect("classroom_detail", pk=room.pk)

    req_qs = room.maintenance_requests.order_by("-created_at")
    if role in ("student", "staff"):
        req_qs = req_qs.filter(reported_by=request.user)
    elif role == "faculty":
        req_qs = req_qs.filter(Q(reported_by=request.user) | Q(assigned_to=request.user))
    return render(request, "campus/classroom_detail.html", {
        "room": room,
        "assets": room.assets.select_related("category").all(),
        "requests": req_qs[:10],
        "statuses": Room.STATUSES,
        "user_role": role,
    })


@login_required
@require_roles("admin")
def classroom_create(request):
    if request.method == "POST":
        form = ClassroomForm(request.POST)
        if form.is_valid():
            room = form.save(commit=False)
            room.room_type = "classroom"
            room.save()
            AuditLog.objects.create(actor=request.user, action="CREATE_CLASSROOM", object_type="Room", object_id=str(room.pk), details=str(room))
            messages.success(request, f"Classroom {room} added.")
            return redirect("classroom_list")
    else:
        form = ClassroomForm()
    return render(request, "campus/form.html", {"form": form, "title": "Add New Classroom"})


@login_required
@require_roles("admin")
def classroom_edit(request, pk):
    room = get_object_or_404(Room, pk=pk, room_type="classroom")
    if request.method == "POST":
        form = ClassroomForm(request.POST, instance=room)
        if form.is_valid():
            room = form.save()
            AuditLog.objects.create(actor=request.user, action="UPDATE_CLASSROOM", object_type="Room", object_id=str(room.pk), details=str(room))
            messages.success(request, f"Classroom {room} updated.")
            return redirect("classroom_detail", pk=room.pk)
    else:
        form = ClassroomForm(instance=room)
    return render(request, "campus/form.html", {"form": form, "title": f"Edit Classroom · {room}"})


@login_required
@require_roles("admin")
def classroom_delete(request, pk):
    room = get_object_or_404(Room, pk=pk, room_type="classroom")
    if request.method == "POST":
        label = str(room)
        room_pk = str(room.pk)
        room.delete()
        AuditLog.objects.filter(action="DELETE_ROOM", object_id=room_pk, actor__isnull=True).update(actor=request.user)
        messages.success(request, f"Classroom {label} deleted and recorded in Audit Logs.")
        return redirect("classroom_list")
    return render(request, "campus/confirm_delete.html", {"object": room, "cancel_url_name": "classroom_list", "item_type": "Classroom"})


@login_required
def lab_list(request):
    role = get_user_role(request.user)
    status_filter = request.GET.get("status", "")
    base_qs = Room.objects.select_related("building", "department").prefetch_related("assets").filter(room_type="laboratory")
    lab_agg = base_qs.aggregate(
        total=Count("id"),
        available=Count("id", filter=Q(status="available")),
        computers=Sum("computer_count"),
    )
    equip_agg = Asset.objects.filter(room__room_type="laboratory").aggregate(
        avail=Sum("quantity", filter=Q(status="available")),
        damaged=Sum("quantity", filter=Q(status__in=["repair", "damaged"])),
    )
    qs = base_qs.filter(status=status_filter) if status_filter in dict(Room.STATUSES) else base_qs
    page_obj, page_qs = _paginate(request, qs, per_page=10)

    labs_data = []
    for lab in page_obj:
        assets = lab.assets.all()
        labs_data.append({
            "room": lab,
            "available_qty": sum(a.quantity for a in assets if a.status == "available"),
            "allocated_qty": sum(a.quantity for a in assets if a.status == "allocated"),
            "damaged_qty": sum(a.quantity for a in assets if a.status in ("repair", "damaged")),
        })

    return render(request, "campus/labs.html", {
        "labs": labs_data,
        "page_obj": page_obj,
        "page_qs": page_qs,
        "status_filter": status_filter,
        "statuses": Room.STATUSES,
        "total_labs": lab_agg["total"] or 0,
        "available_labs": lab_agg["available"] or 0,
        "total_computers": lab_agg["computers"] or 0,
        "available_equip": equip_agg["avail"] or 0,
        "damaged_equip": equip_agg["damaged"] or 0,
        "user_role": role,
    })


@login_required
def lab_detail(request, pk):
    lab = get_object_or_404(Room.objects.select_related("building", "department"), pk=pk, room_type="laboratory")
    role = get_user_role(request.user)
    if request.method == "POST" and role == "admin":
        new_status = request.POST.get("status")
        if new_status in dict(Room.STATUSES):
            lab.status = new_status
            lab.save(update_fields=["status"])
            AuditLog.objects.create(actor=request.user, action="UPDATE_LAB_STATUS", object_type="Room", object_id=str(lab.pk), details=f"{lab} -> {new_status}")
            messages.success(request, f"Lab availability updated to {lab.get_status_display()}.")
            return redirect("lab_detail", pk=lab.pk)

    assets = lab.assets.select_related("category").all()
    available_assets = assets.filter(status="available")
    damaged_assets = assets.filter(status__in=["repair", "damaged"])
    return render(request, "campus/lab_detail.html", {
        "lab": lab,
        "assets": assets,
        "available_assets": available_assets,
        "damaged_assets": damaged_assets,
        "requests": lab.maintenance_requests.order_by("-created_at")[:10],
        "statuses": Room.STATUSES,
        "user_role": role,
    })


@login_required
@require_roles("admin")
def lab_create(request):
    if request.method == "POST":
        form = LabForm(request.POST)
        if form.is_valid():
            lab = form.save(commit=False)
            lab.room_type = "laboratory"
            lab.save()
            AuditLog.objects.create(actor=request.user, action="CREATE_LAB", object_type="Room", object_id=str(lab.pk), details=str(lab))
            messages.success(request, f"Laboratory {lab} added.")
            return redirect("lab_list")
    else:
        form = LabForm()
    return render(request, "campus/form.html", {"form": form, "title": "Add New Laboratory"})


@login_required
@require_roles("admin")
def lab_edit(request, pk):
    lab = get_object_or_404(Room, pk=pk, room_type="laboratory")
    if request.method == "POST":
        form = LabForm(request.POST, instance=lab)
        if form.is_valid():
            lab = form.save()
            AuditLog.objects.create(actor=request.user, action="UPDATE_LAB", object_type="Room", object_id=str(lab.pk), details=str(lab))
            messages.success(request, f"Laboratory {lab} updated.")
            return redirect("lab_detail", pk=lab.pk)
    else:
        form = LabForm(instance=lab)
    return render(request, "campus/form.html", {"form": form, "title": f"Edit Laboratory · {lab}"})


@login_required
@require_roles("admin")
def lab_delete(request, pk):
    lab = get_object_or_404(Room, pk=pk, room_type="laboratory")
    if request.method == "POST":
        label = str(lab)
        lab_pk = str(lab.pk)
        lab.delete()
        AuditLog.objects.filter(action="DELETE_ROOM", object_id=lab_pk, actor__isnull=True).update(actor=request.user)
        messages.success(request, f"Laboratory {label} deleted and recorded in Audit Logs.")
        return redirect("lab_list")
    return render(request, "campus/confirm_delete.html", {"object": lab, "cancel_url_name": "lab_list", "item_type": "Laboratory"})


@login_required
@require_roles("admin")
def audit_logs(request):
    filter_type = request.GET.get("filter", "all")
    logs = AuditLog.objects.select_related("actor").all()
    if filter_type == "deleted":
        logs = logs.filter(action__startswith="DELETE_")
    counts = AuditLog.objects.aggregate(
        total=Count("id"),
        deleted=Count("id", filter=Q(action__startswith="DELETE_")),
    )
    page_obj, page_qs = _paginate(request, logs, per_page=20)
    return render(request, "campus/audit_logs.html", {
        "logs": page_obj,
        "page_obj": page_obj,
        "page_qs": page_qs,
        "filter_type": filter_type,
        "deleted_count": counts["deleted"] or 0,
        "total_count": counts["total"] or 0,
    })


@login_required
def resource_list(request):
    role = get_user_role(request.user)
    status_filter = request.GET.get("status", "")
    asset_agg = Asset.objects.aggregate(
        total=Sum("quantity"),
        damaged=Sum("quantity", filter=Q(status__in=["repair", "damaged"])),
        retired=Sum("quantity", filter=Q(status="retired")),
    )
    total_qty = asset_agg["total"] or 0
    damaged_qty_total = asset_agg["damaged"] or 0
    retired_qty_total = asset_agg["retired"] or 0
    allocated_qty_total = ResourceAllocation.objects.filter(returned_at__isnull=True).aggregate(n=Sum("quantity"))["n"] or 0
    available_qty_total = max(0, total_qty - allocated_qty_total - damaged_qty_total - retired_qty_total)

    qs = Asset.objects.select_related("category", "room").prefetch_related("allocations").order_by("asset_tag")
    if status_filter in dict(Asset.STATUSES):
        qs = qs.filter(status=status_filter)
    page_obj, page_qs = _paginate(request, qs, per_page=10)

    rows = []
    for asset in page_obj:
        active_alloc = sum(al.quantity for al in asset.allocations.all() if al.returned_at is None)
        avail = 0 if asset.status in ("repair", "damaged", "retired") else max(0, asset.quantity - active_alloc)
        rows.append({
            "asset": asset,
            "allocated_qty": active_alloc,
            "available_qty": avail,
        })

    return render(request, "campus/resources.html", {
        "rows": rows,
        "page_obj": page_obj,
        "page_qs": page_qs,
        "status_filter": status_filter,
        "statuses": Asset.STATUSES,
        "total_qty": total_qty,
        "available_qty_total": available_qty_total,
        "allocated_qty_total": allocated_qty_total,
        "damaged_qty_total": damaged_qty_total,
        "user_role": role,
    })


@login_required
def resource_detail(request, pk):
    asset = get_object_or_404(Asset.objects.select_related("category", "room"), pk=pk)
    role = get_user_role(request.user)
    allocations = asset.allocations.select_related("room", "allocated_by").order_by("-allocated_at")
    active_alloc = sum(al.quantity for al in allocations if al.returned_at is None)
    available_qty = 0 if asset.status in ("repair", "damaged", "retired") else max(0, asset.quantity - active_alloc)
    return render(request, "campus/resource_detail.html", {
        "asset": asset,
        "allocations": allocations,
        "allocated_qty": active_alloc,
        "available_qty": available_qty,
        "user_role": role,
    })


@login_required
@require_roles("admin")
def create_resource(request):
    if request.method == "POST":
        form = AssetForm(request.POST)
        if form.is_valid():
            asset = form.save()
            AuditLog.objects.create(actor=request.user, action="CREATE_ASSET", object_type="Asset", object_id=str(asset.pk), details=asset.name)
            messages.success(request, f"Resource {asset.asset_tag} added.")
            return redirect("resource_list")
    else:
        form = AssetForm()
    return render(request, "campus/form.html", {"form": form, "title": "Add New Resource / Equipment"})


@login_required
@require_roles("admin")
def edit_resource(request, pk):
    asset = get_object_or_404(Asset, pk=pk)
    if request.method == "POST":
        form = AssetForm(request.POST, instance=asset)
        if form.is_valid():
            asset = form.save()
            AuditLog.objects.create(actor=request.user, action="UPDATE_ASSET", object_type="Asset", object_id=str(asset.pk), details=asset.name)
            messages.success(request, f"Resource {asset.asset_tag} updated.")
            return redirect("resource_detail", pk=asset.pk)
    else:
        form = AssetForm(instance=asset)
    return render(request, "campus/form.html", {"form": form, "title": f"Update Resource · {asset.asset_tag}"})


@login_required
@require_roles("admin")
def delete_resource(request, pk):
    asset = get_object_or_404(Asset, pk=pk)
    if request.method == "POST":
        tag = asset.asset_tag
        asset_pk = str(pk)
        try:
            asset.delete()
            AuditLog.objects.filter(action="DELETE_ASSET", object_id=asset_pk, actor__isnull=True).update(actor=request.user)
            messages.success(request, f"Resource {tag} deleted and recorded in Audit Logs.")
        except Exception:
            messages.error(request, f"Cannot delete {tag} because it has active allocation history.")
        return redirect("resource_list")
    return render(request, "campus/confirm_delete.html", {"object": asset, "cancel_url_name": "resource_list", "item_type": "Resource"})


@login_required
def maintenance_list(request):
    role = get_user_role(request.user)
    status_filter = request.GET.get("status", "")
    qs = MaintenanceRequest.objects.select_related("room", "asset", "assigned_to", "reported_by").order_by("-created_at")
    if role in ("student", "faculty", "staff"):
        qs = qs.filter(reported_by=request.user)

    agg = qs.aggregate(
        total=Count("id"),
        pending=Count("id", filter=~Q(status__in=["resolved", "closed"])),
        urgent=Count("id", filter=Q(priority__in=["high", "critical"]) & ~Q(status__in=["resolved", "closed"])),
        completed=Count("id", filter=Q(status__in=["resolved", "closed"])),
    )
    total_count = agg["total"] or 0
    pending_count = agg["pending"] or 0
    urgent_count = agg["urgent"] or 0
    completed_count = agg["completed"] or 0

    if status_filter in dict(MaintenanceRequest.STATUSES):
        qs = qs.filter(status=status_filter)
    page_obj, page_qs = _paginate(request, qs, per_page=10)

    return render(request, "campus/maintenance_list.html", {
        "tickets": page_obj,
        "page_obj": page_obj,
        "page_qs": page_qs,
        "status_filter": status_filter,
        "statuses": MaintenanceRequest.STATUSES,
        "total_count": total_count,
        "pending_count": pending_count,
        "urgent_count": urgent_count,
        "completed_count": completed_count,
        "user_role": role,
    })


@login_required
def create_maintenance(request):
    if request.method == "POST":
        form = MaintenanceRequestForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.reported_by = request.user
            item.save()
            AuditLog.objects.create(actor=request.user, action="CREATE_MAINTENANCE", object_type="MaintenanceRequest", object_id=str(item.pk), details=item.ticket_number)
            messages.success(request, f"Complaint {item.ticket_number} submitted.")
            return redirect("maintenance_list")
    else:
        form = MaintenanceRequestForm()
    return render(request, "campus/form.html", {"form": form, "title": "Submit Maintenance Complaint"})


@login_required
def edit_maintenance(request, pk):
    item = get_object_or_404(MaintenanceRequest, pk=pk)
    role = get_user_role(request.user)
    if role != "admin" and not (item.reported_by == request.user and item.status == "open"):
        messages.error(request, "You can only edit your own open complaints.")
        return redirect("maintenance_detail", pk=item.pk)
    if request.method == "POST":
        form = MaintenanceRequestForm(request.POST, instance=item)
        if form.is_valid():
            item = form.save()
            AuditLog.objects.create(actor=request.user, action="UPDATE_MAINTENANCE", object_type="MaintenanceRequest", object_id=str(item.pk), details=item.ticket_number)
            messages.success(request, f"Complaint {item.ticket_number} updated.")
            return redirect("maintenance_detail", pk=item.pk)
    else:
        form = MaintenanceRequestForm(instance=item)
    return render(request, "campus/form.html", {"form": form, "title": f"Edit Complaint · {item.ticket_number}"})


@login_required
def delete_maintenance(request, pk):
    item = get_object_or_404(MaintenanceRequest, pk=pk)
    role = get_user_role(request.user)
    if role != "admin" and not (item.reported_by == request.user and item.status == "open"):
        messages.error(request, "Only administrators (or the reporter while open) can delete complaints.")
        return redirect("maintenance_list")
    if request.method == "POST":
        ticket_no = item.ticket_number
        item_pk = str(item.pk)
        item.delete()
        AuditLog.objects.filter(action="DELETE_MAINTENANCEREQUEST", object_id=item_pk, actor__isnull=True).update(actor=request.user)
        messages.success(request, f"Complaint {ticket_no} deleted and recorded in Audit Logs.")
        return redirect("maintenance_list")
    return render(request, "campus/confirm_delete.html", {"object": item, "cancel_url_name": "maintenance_list", "item_type": "Maintenance Complaint"})


@login_required
def student_list(request):
    role = get_user_role(request.user)
    qs = Student.objects.select_related("department", "user").order_by("student_id")
    st_agg = qs.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status="active")),
    )
    my_complaints = list(MaintenanceRequest.objects.select_related("room", "asset", "assigned_to").filter(reported_by=request.user).order_by("-created_at")[:10])
    pending_activities = [t for t in my_complaints if t.status not in ("resolved", "closed")]
    available_resources = Asset.objects.filter(status="available").aggregate(n=Sum("quantity"))["n"] or 0
    page_obj, page_qs = _paginate(request, qs, per_page=10)

    return render(request, "campus/student_list.html", {
        "students": page_obj,
        "page_obj": page_obj,
        "page_qs": page_qs,
        "total_students": st_agg["total"] or 0,
        "active_students": st_agg["active"] or 0,
        "my_complaints": my_complaints,
        "pending_activities": pending_activities,
        "pending_count": len(pending_activities),
        "available_resources": available_resources,
        "user_role": role,
    })


@login_required
def student_detail(request, pk):
    student = get_object_or_404(Student.objects.select_related("department", "user"), pk=pk)
    role = get_user_role(request.user)
    can_view_complaints = role in ("admin", "technician") or (student.user_id and student.user_id == request.user.id)
    if student.user_id and can_view_complaints:
        complaints = MaintenanceRequest.objects.select_related("room", "asset", "assigned_to").filter(reported_by=student.user).order_by("-created_at")
    elif student.user_id and role == "faculty":
        complaints = MaintenanceRequest.objects.select_related("room", "asset", "assigned_to").filter(reported_by=student.user).filter(Q(reported_by=request.user) | Q(assigned_to=request.user)).order_by("-created_at")
    else:
        complaints = MaintenanceRequest.objects.none()
    pending_complaints = complaints.exclude(status__in=["resolved", "closed"])
    return render(request, "campus/student_detail.html", {
        "student": student,
        "complaints": complaints,
        "pending_complaints": pending_complaints,
        "user_role": role,
    })


@login_required
@require_roles("admin")
def student_create(request):
    if request.method == "POST":
        form = StudentForm(request.POST)
        if form.is_valid():
            st = form.save()
            AuditLog.objects.create(actor=request.user, action="CREATE_STUDENT", object_type="Student", object_id=str(st.pk), details=st.full_name)
            messages.success(request, f"Student {st.full_name} added.")
            return redirect("student_list")
    else:
        form = StudentForm()
    return render(request, "campus/form.html", {"form": form, "title": "Add Student"})


@login_required
@require_roles("admin")
def student_edit(request, pk):
    st = get_object_or_404(Student, pk=pk)
    if request.method == "POST":
        form = StudentForm(request.POST, instance=st)
        if form.is_valid():
            st = form.save()
            AuditLog.objects.create(actor=request.user, action="UPDATE_STUDENT", object_type="Student", object_id=str(st.pk), details=st.full_name)
            messages.success(request, f"Student {st.full_name} updated.")
            return redirect("student_detail", pk=st.pk)
    else:
        form = StudentForm(instance=st)
    return render(request, "campus/form.html", {"form": form, "title": f"Edit Student · {st.full_name}"})


@login_required
@require_roles("admin")
def student_delete(request, pk):
    st = get_object_or_404(Student, pk=pk)
    if request.method == "POST":
        sname = st.full_name
        st_pk = str(st.pk)
        st.delete()
        AuditLog.objects.filter(action="DELETE_STUDENT", object_id=st_pk, actor__isnull=True).update(actor=request.user)
        messages.success(request, f"Student {sname} deleted and recorded in Audit Logs.")
        return redirect("student_list")
    return render(request, "campus/confirm_delete.html", {"object": st, "cancel_url_name": "student_list", "item_type": "Student"})


@login_required
def faculty_list(request):
    role = get_user_role(request.user)
    qs = Faculty.objects.select_related("department", "user").order_by("employee_id")
    total_assigned = MaintenanceRequest.objects.filter(assigned_to__isnull=False).exclude(status__in=["resolved", "closed"]).count()
    total_completed = MaintenanceRequest.objects.filter(assigned_to__isnull=False, status__in=["resolved", "closed"]).count()
    page_obj, page_qs = _paginate(request, qs, per_page=10)
    user_ids = [f.user_id for f in page_obj if f.user_id]
    counts_by_user = {}
    if user_ids:
        for row in MaintenanceRequest.objects.filter(assigned_to_id__in=user_ids).values("assigned_to_id", "status").annotate(c=Count("id")):
            uid = row["assigned_to_id"]
            entry = counts_by_user.setdefault(uid, {"assigned": 0, "completed": 0})
            if row["status"] in ("resolved", "closed"):
                entry["completed"] += row["c"]
            else:
                entry["assigned"] += row["c"]

    faculty_rows = []
    for f in page_obj:
        c_info = counts_by_user.get(f.user_id, {"assigned": 0, "completed": 0})
        faculty_rows.append({
            "faculty": f,
            "assigned_count": c_info["assigned"],
            "completed_count": c_info["completed"],
        })

    my_assigned = MaintenanceRequest.objects.select_related("room", "asset").filter(assigned_to=request.user).order_by("-created_at")[:10]
    return render(request, "campus/faculty_list.html", {
        "rows": faculty_rows,
        "page_obj": page_obj,
        "page_qs": page_qs,
        "total_faculty": qs.count(),
        "total_assigned": total_assigned,
        "total_completed": total_completed,
        "my_assigned": my_assigned,
        "user_role": role,
    })


@login_required
def faculty_detail(request, pk):
    fac = get_object_or_404(Faculty.objects.select_related("department", "user"), pk=pk)
    role = get_user_role(request.user)
    can_view_work = role in ("admin", "technician") or (role == "faculty" and fac.user_id and fac.user_id == request.user.id)
    assigned_tickets = MaintenanceRequest.objects.select_related("room", "asset").filter(assigned_to=fac.user).order_by("-created_at") if (fac.user_id and can_view_work) else MaintenanceRequest.objects.none()
    repair_logs = MaintenanceRecord.objects.select_related("request").filter(technician=fac.user).order_by("-recorded_at") if (fac.user_id and can_view_work) else MaintenanceRecord.objects.none()
    return render(request, "campus/faculty_detail.html", {
        "faculty": fac,
        "assigned_tickets": assigned_tickets,
        "repair_logs": repair_logs,
        "user_role": role,
    })


@login_required
@require_roles("admin")
def faculty_create(request):
    if request.method == "POST":
        form = FacultyForm(request.POST)
        if form.is_valid():
            fac = form.save()
            AuditLog.objects.create(actor=request.user, action="CREATE_FACULTY", object_type="Faculty", object_id=str(fac.pk), details=fac.full_name)
            messages.success(request, f"Faculty {fac.full_name} added.")
            return redirect("faculty_list")
    else:
        form = FacultyForm()
    return render(request, "campus/form.html", {"form": form, "title": "Add Faculty Member"})


@login_required
@require_roles("admin")
def faculty_edit(request, pk):
    fac = get_object_or_404(Faculty, pk=pk)
    if request.method == "POST":
        form = FacultyForm(request.POST, instance=fac)
        if form.is_valid():
            fac = form.save()
            AuditLog.objects.create(actor=request.user, action="UPDATE_FACULTY", object_type="Faculty", object_id=str(fac.pk), details=fac.full_name)
            messages.success(request, f"Faculty {fac.full_name} updated.")
            return redirect("faculty_detail", pk=fac.pk)
    else:
        form = FacultyForm(instance=fac)
    return render(request, "campus/form.html", {"form": form, "title": f"Edit Faculty · {fac.full_name}"})


@login_required
@require_roles("admin")
def faculty_delete(request, pk):
    fac = get_object_or_404(Faculty, pk=pk)
    if request.method == "POST":
        fname = fac.full_name
        fac_pk = str(fac.pk)
        fac.delete()
        AuditLog.objects.filter(action="DELETE_FACULTY", object_id=fac_pk, actor__isnull=True).update(actor=request.user)
        messages.success(request, f"Faculty {fname} deleted and recorded in Audit Logs.")
        return redirect("faculty_list")
    return render(request, "campus/confirm_delete.html", {"object": fac, "cancel_url_name": "faculty_list", "item_type": "Faculty"})


@login_required
def maintenance_detail(request, pk):
    item = get_object_or_404(MaintenanceRequest.objects.select_related("room", "asset", "reported_by", "assigned_to"), pk=pk)
    role = get_user_role(request.user)
    if role in ("student", "staff") and item.reported_by_id != request.user.id:
        messages.error(request, "Access denied: you can only view your own maintenance complaints.")
        return redirect("maintenance_list")
    if role == "faculty" and item.reported_by_id != request.user.id and item.assigned_to_id != request.user.id:
        messages.error(request, "Access denied: you can only view complaints reported by or assigned to you.")
        return redirect("maintenance_list")
    User = get_user_model()
    technicians = User.objects.filter(campus_profile__role__in=["technician", "faculty"]) | User.objects.filter(is_staff=True)
    technicians = technicians.distinct()
    work_form = MaintenanceRecordForm()

    can_handle = role in ("admin", "technician") or (role == "faculty" and item.assigned_to_id == request.user.id)
    if request.method == "POST" and can_handle:
        action = request.POST.get("action")
        if action == "update_ticket":
            new_status = request.POST.get("status")
            if new_status in dict(MaintenanceRequest.STATUSES):
                item.status = new_status
            tech_id = request.POST.get("assigned_to")
            if role == "admin" and tech_id:
                item.assigned_to = get_object_or_404(User, pk=tech_id)
                if item.status == "open":
                    item.status = "assigned"
            item.resolution_notes = request.POST.get("resolution_notes", item.resolution_notes)
            item.save()
            AuditLog.objects.create(actor=request.user, action="UPDATE_MAINTENANCE_STATUS", object_type="MaintenanceRequest", object_id=str(item.pk), details=f"{item.ticket_number} -> {item.status} (assigned: {item.assigned_to or 'Unassigned'})")
            messages.success(request, f"Ticket {item.ticket_number} updated.")
            return redirect("maintenance_detail", pk=item.pk)
        elif action == "add_work":
            work_form = MaintenanceRecordForm(request.POST)
            if work_form.is_valid():
                rec = work_form.save(commit=False)
                rec.request = item
                rec.technician = request.user
                rec.save()
                if request.POST.get("mark_resolved"):
                    item.status = "resolved"
                    item.save()
                AuditLog.objects.create(actor=request.user, action="ADD_REPAIR_RECORD", object_type="MaintenanceRecord", object_id=str(rec.pk), details=f"{item.ticket_number}: {rec.work_performed[:80]}")
                messages.success(request, "Repair work record added.")
                return redirect("maintenance_detail", pk=item.pk)
        elif action == "mark_completed":
            item.status = "resolved"
            item.save()
            AuditLog.objects.create(actor=request.user, action="COMPLETE_MAINTENANCE", object_type="MaintenanceRequest", object_id=str(item.pk), details=f"{item.ticket_number} marked resolved")
            messages.success(request, f"Ticket {item.ticket_number} marked as completed.")
            return redirect("maintenance_detail", pk=item.pk)

    return render(request, "campus/maintenance_detail.html", {
        "ticket": item,
        "records": item.records.select_related("technician").order_by("-recorded_at"),
        "work_form": work_form,
        "technicians": technicians,
        "statuses": MaintenanceRequest.STATUSES,
        "user_role": role,
    })


@login_required
@require_roles("admin")
def create_allocation(request):
    if request.method == "POST":
        form = ResourceAllocationForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                asset = Asset.objects.select_for_update().get(pk=form.cleaned_data["asset"].pk)
                if asset.status in ("repair", "damaged", "retired"):
                    messages.error(request, f"{asset.asset_tag} is currently {asset.get_status_display()} and cannot be allocated.")
                    return render(request, "campus/form.html", {"form": form, "title": "Allocate a Resource"})
                active_alloc = ResourceAllocation.objects.filter(asset=asset, returned_at__isnull=True).aggregate(n=Sum("quantity"))["n"] or 0
                requested_qty = form.cleaned_data["quantity"]
                if requested_qty <= 0 or active_alloc + requested_qty > asset.quantity:
                    avail = max(0, asset.quantity - active_alloc)
                    messages.error(request, f"Cannot allocate {requested_qty} unit(s): only {avail} available.")
                    return render(request, "campus/form.html", {"form": form, "title": "Allocate a Resource"})
                item = form.save(commit=False)
                item.allocated_by = request.user
                item.save()
                if active_alloc + requested_qty >= asset.quantity:
                    asset.status = "allocated"
                    asset.save(update_fields=["status"])
                AuditLog.objects.create(actor=request.user, action="CREATE_ALLOCATION", object_type="ResourceAllocation", object_id=str(item.pk), details=f"{asset.asset_tag} x{item.quantity} -> {item.allocated_to}")
            messages.success(request, "Resource allocation recorded.")
            return redirect("records", section="allocations")
    else:
        form = ResourceAllocationForm()
    return render(request, "campus/form.html", {"form": form, "title": "Allocate a Resource"})


@login_required
@require_roles("admin")
def return_allocation(request, pk):
    alloc = get_object_or_404(ResourceAllocation, pk=pk)
    if request.method == "POST" and alloc.returned_at is None:
        alloc.returned_at = timezone.now()
        alloc.save(update_fields=["returned_at"])
        alloc.asset.status = "available"
        alloc.asset.save(update_fields=["status"])
        AuditLog.objects.create(actor=request.user, action="RETURN_ALLOCATION", object_type="ResourceAllocation", object_id=str(alloc.pk), details=f"{alloc.asset.asset_tag} returned from {alloc.allocated_to}")
        messages.success(request, f"Returned {alloc.asset.asset_tag} to available pool.")
    return redirect("records", section="allocations")


@login_required
@require_roles("admin")
def reports(request):
    total_resources = Asset.objects.aggregate(n=Sum("quantity"))["n"] or 0
    available_resources = Asset.objects.filter(status="available").aggregate(n=Sum("quantity"))["n"] or 0
    damaged_resources = Asset.objects.filter(status__in=["repair", "damaged"]).aggregate(n=Sum("quantity"))["n"] or 0
    pending_complaints = MaintenanceRequest.objects.exclude(status__in=["resolved", "closed"]).count()
    completed_maintenance = MaintenanceRequest.objects.filter(status__in=["resolved", "closed"]).count()
    return render(request, "campus/reports.html", {
        "total_resources": total_resources,
        "available_resources": available_resources,
        "damaged_resources": damaged_resources,
        "pending_complaints": pending_complaints,
        "completed_maintenance": completed_maintenance,
        "asset_status": Asset.objects.values("status").annotate(total=Sum("quantity")),
        "issue_status": MaintenanceRequest.objects.values("status").annotate(total=Count("id")),
        "room_status": Room.objects.values("status").annotate(total=Count("id")),
        "maintenance_cost": MaintenanceRecord.objects.aggregate(total=Sum("parts_cost"))["total"] or 0,
    })
