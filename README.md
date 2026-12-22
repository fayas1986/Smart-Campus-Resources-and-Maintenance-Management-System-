# Academia Connect — Smart Campus Management System

A Django + MySQL web application inspired by the supplied Academia Connect dashboard reference. It combines academic overview widgets with the requested campus resource and maintenance workflows.

## Technology
- Python 3.10+
- Django 5.2
- MySQL 8.x (`mysqlclient`)
- Django Templates, HTML, CSS, Bootstrap-like responsive styling, JavaScript
- Chart.js for dashboard charts

## Reference repositories used as design/requirements inputs
This project is a fresh implementation; it does not copy their source files.
1. [CampusFix](https://github.com/KaumudiShinde/CampusFix) — building/room model, room status, issue categories, SLA-oriented maintenance concepts and campus analytics.
2. [IT Asset Management](https://github.com/Ayush-Awasthi01/IT-Asset-Management) — asset register, department/location relationships, assignment history, maintenance and audit-oriented administration.
3. [Django Asset Management](https://github.com/metazool/asset_management) — laboratory equipment tracking, calibration/maintenance history and role-aware asset operations.
4. [Complain-Management-system](https://github.com/hrshilll/Complain-Management-system) — student/faculty/admin complaint lifecycle, assignment, priority, resolution and audit workflow.

## Modules included
- Dashboard: student/faculty/course/maintenance KPIs, room availability, issue chart, fee snapshot, recent requests and calendar.
- Students, faculty and courses.
- Buildings, classrooms and laboratories.
- Resource categories, asset register and resource allocations.
- Maintenance requests with ticket IDs, priority, status, room/asset association and technician assignment.
- Maintenance work records and cost capture.
- Laboratory calibration certificates/history and a basic audit-log entity.
- Academic calendar and fee transaction records.
- Django Admin for full create/read/update/delete management.

## Setup (Windows / VS Code)
1. Install Python 3.10+ and MySQL 8.x.
2. Create the database (use MySQL Workbench or mysql CLI):

   ```sql
   CREATE DATABASE academia_connect CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

3. Open this folder in VS Code, then in the terminal:

   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```

4. Edit `.env` with your MySQL username and password.
5. Create schema and administrator:

   ```powershell
   python manage.py makemigrations campus
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```

6. Open `http://127.0.0.1:8000/` and sign in. Admin CRUD is at `http://127.0.0.1:8000/admin/`.

## Important implementation notes
- The project uses MySQL directly from the start; it does not use SQLite.
- Set `DJANGO_DEBUG=False`, use a strong secret key, configure allowed hosts, HTTPS, backups and production static/media storage before deployment.
- Create campus records via Django Admin first; the dashboard is data-driven and will show zero/empty states until data is entered.
- This is an academic MVP foundation, not a production-certified campus ERP. Add granular per-role permissions, automated tests, audit event logging, pagination, notifications, and approval policies before real institutional use.
- Fee tracking is included only because it appears in the supplied dashboard reference; it is not a core feature of the original resource-maintenance scope.
