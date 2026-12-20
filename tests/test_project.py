
from datetime import date, timedelta

from app.models.project import Project, ProjectAssignment
from app.models.audit_log import AuditLog


def project_payload():
    return {
        "name": "Employee Portal Upgrade",
        "description": "Upgrade the internal employee portal",
        "start_date": date.today().isoformat(),
        "end_date": (
            date.today() + timedelta(days=60)
        ).isoformat()
    }


def create_project(client, admin_headers, **overrides):
    payload = project_payload()
    payload.update(overrides)

    response = client.post(
        "/projects/",
        json=payload,
        headers=admin_headers
    )

    assert response.status_code == 201
    return response.json()


# 1. Admin can create a project
def test_admin_can_create_project(client, admin_headers):
    response = client.post(
        "/projects/",
        json=project_payload(),
        headers=admin_headers
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Employee Portal Upgrade"
    assert response.json()["status"] == "planned"


# 2. HR can create a project
def test_hr_can_create_project(client, hr_headers):
    response = client.post(
        "/projects/",
        json=project_payload(),
        headers=hr_headers
    )

    assert response.status_code == 201


# 3. Employee cannot create a project
def test_employee_cannot_create_project(
    client, employee_headers
):
    response = client.post(
        "/projects/",
        json=project_payload(),
        headers=employee_headers
    )

    assert response.status_code == 403


# 4. Project creation rejects invalid date range
def test_project_rejects_invalid_date_range(
    client, admin_headers
):
    start = date.today() + timedelta(days=30)
    end = date.today() + timedelta(days=10)

    payload = {
        "name": "Invalid Project",
        "start_date": start.isoformat(),
        "end_date": end.isoformat()
    }

    response = client.post(
        "/projects/",
        json=payload,
        headers=admin_headers
    )

    assert response.status_code == 422


# 5. Project creation rejects nonexistent manager
def test_project_rejects_invalid_manager(client, admin_headers):
    payload = project_payload()
    payload["manager_id"] = 999999

    response = client.post(
        "/projects/",
        json=payload,
        headers=admin_headers
    )

    assert response.status_code == 404


# 6. Project creation generates audit log
def test_project_creation_creates_audit_log(
    client, admin_headers, db_session
):
    project = create_project(
        client, admin_headers
    )

    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "CREATE",
        AuditLog.resource_type == "project",
        AuditLog.resource_id == project["id"]
    ).first()

    assert audit is not None


# 7. Admin can view all projects
def test_admin_can_view_all_projects(
    client, admin_headers
):
    create_project(client, admin_headers)

    response = client.get(
        "/projects/",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert len(response.json()) >= 1


# 8. Employee only sees assigned or managed projects
def test_employee_sees_only_accessible_projects(
    client, admin_headers, linked_employee
):
    create_project(
        client,
        admin_headers,
        name="Accessible Project",
        manager_id=linked_employee["employee"].id
    )

    create_project(
        client,
        admin_headers,
        name="Private Project"
    )

    response = client.get(
        "/projects/",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 200

    names = [project["name"] for project in response.json()]

    assert "Accessible Project" in names
    assert "Private Project" not in names


# 9. Employee cannot view an unrelated project
def test_employee_cannot_view_unassigned_project(
    client, admin_headers, linked_employee
):
    project = create_project(
        client, admin_headers
    )

    response = client.get(
        f"/projects/{project['id']}",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 403


# 10. Project manager can view project details
def test_project_manager_can_view_project(
    client, admin_headers, linked_employee
):
    project = create_project(
        client,
        admin_headers,
        manager_id=linked_employee["employee"].id
    )

    response = client.get(
        f"/projects/{project['id']}",
        headers=linked_employee["headers"]
    )

    assert response.status_code == 200
    assert response.json()["id"] == project["id"]


# 11. Nonexistent project returns 404
def test_nonexistent_project_returns_404(
    client, admin_headers
):
    response = client.get(
        "/projects/999999",
        headers=admin_headers
    )

    assert response.status_code == 404



# ---------------- PROJECT UPDATE ----------------

def test_admin_can_update_project(client, admin_headers):
    project = create_project(client, admin_headers)

    response = client.patch(
        f"/projects/{project['id']}",
        json={"name": "Updated Employee Portal"},
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Employee Portal"


def test_employee_cannot_update_project(
    client, employee_headers, admin_headers
):
    project = create_project(client, admin_headers)

    response = client.patch(
        f"/projects/{project['id']}",
        json={"name": "Unauthorized Update"},
        headers=employee_headers
    )

    assert response.status_code == 403


def test_update_project_creates_audit_log(
    client, admin_headers, db_session
):
    project = create_project(client, admin_headers)

    response = client.patch(
        f"/projects/{project['id']}",
        json={"name": "Audited Project Update"},
        headers=admin_headers
    )

    assert response.status_code == 200

    audit = db_session.query(AuditLog).filter_by(
        resource_type="project",
        resource_id=project["id"],
        action="UPDATE"
    ).first()

    assert audit is not None


# ---------------- PROJECT DELETION ----------------

def test_admin_can_delete_project(client, admin_headers):
    project = create_project(client, admin_headers)

    response = client.delete(
        f"/projects/{project['id']}",
        headers=admin_headers
    )

    assert response.status_code == 204


def test_hr_cannot_delete_project(client, hr_headers, admin_headers):
    project = create_project(client, admin_headers)

    response = client.delete(
        f"/projects/{project['id']}",
        headers=hr_headers
    )

    assert response.status_code == 403


def test_employee_cannot_delete_project(
    client, employee_headers, admin_headers
):
    project = create_project(client, admin_headers)

    response = client.delete(
        f"/projects/{project['id']}",
        headers=employee_headers
    )

    assert response.status_code == 403


def test_delete_project_creates_audit_log(
    client, admin_headers, db_session
):
    project = create_project(client, admin_headers)

    response = client.delete(
        f"/projects/{project['id']}",
        headers=admin_headers
    )

    assert response.status_code == 204

    audit = db_session.query(AuditLog).filter_by(
        resource_type="project",
        resource_id=project["id"],
        action="DELETE"
    ).first()

    assert audit is not None


# ---------------- PROJECT STATUS ----------------

def test_admin_can_update_project_status(client, admin_headers):
    project = create_project(client, admin_headers)

    response = client.patch(
        f"/projects/{project['id']}/status",
        json={"status": "active"},
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "active"


def test_hr_can_update_project_status(client, hr_headers, admin_headers):
    project = create_project(client, admin_headers)

    response = client.patch(
        f"/projects/{project['id']}/status",
        json={"status": "completed"},
        headers=hr_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_employee_cannot_update_project_status(
    client, employee_headers, admin_headers
):
    project = create_project(client, admin_headers)

    response = client.patch(
        f"/projects/{project['id']}/status",
        json={"status": "active"},
        headers=employee_headers
    )

    assert response.status_code == 403


def test_invalid_project_status_returns_422(client, admin_headers):
    project = create_project(client, admin_headers)

    response = client.patch(
        f"/projects/{project['id']}/status",
        json={"status": "invalid_status"},
        headers=admin_headers
    )

    assert response.status_code == 422


def test_status_change_creates_audit_log(
    client, admin_headers, db_session
):
    project = create_project(client, admin_headers)

    response = client.patch(
        f"/projects/{project['id']}/status",
        json={"status": "active"},
        headers=admin_headers
    )

    assert response.status_code == 200

    audit = db_session.query(AuditLog).filter_by(
        resource_type="project",
        resource_id=project["id"],
        action="STATUS_UPDATE"
    ).first()

    assert audit is not None


# ---------------- EMPLOYEE ASSIGNMENT ----------------

def test_admin_can_assign_employee(
    client, admin_headers, existing_employee
):
    project = create_project(client, admin_headers)

    response = client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": existing_employee.id, "role": "developer"},
        headers=admin_headers
    )

    assert response.status_code == 201
    assert response.json()["employee_id"] == existing_employee.id
    assert response.json()["role"] == "developer"


def test_hr_can_assign_employee(
    client, hr_headers, existing_employee, admin_headers
):
    project = create_project(client, admin_headers)

    response = client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": existing_employee.id},
        headers=hr_headers
    )

    assert response.status_code == 201


def test_employee_cannot_assign_employee(
    client, employee_headers, admin_headers, existing_employee
):
    project = create_project(client, admin_headers)

    response = client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": existing_employee.id},
        headers=employee_headers
    )

    assert response.status_code == 403


def test_duplicate_assignment_returns_409(
    client, admin_headers, existing_employee
):
    project = create_project(client, admin_headers)

    payload = {"employee_id": existing_employee.id}

    first = client.post(
        f"/projects/{project['id']}/assignments",
        json=payload,
        headers=admin_headers
    )

    second = client.post(
        f"/projects/{project['id']}/assignments",
        json=payload,
        headers=admin_headers
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_assigning_nonexistent_employee_returns_404(
    client, admin_headers
):
    project = create_project(client, admin_headers)

    response = client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": 999999},
        headers=admin_headers
    )

    assert response.status_code == 404


def test_assignment_creates_audit_log(
    client, admin_headers, existing_employee, db_session
):
    project = create_project(client, admin_headers)

    response = client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": existing_employee.id},
        headers=admin_headers
    )

    assert response.status_code == 201

    audit = db_session.query(AuditLog).filter_by(
        resource_type="project_assignment",
        action="ASSIGN"
    ).first()

    assert audit is not None


# ---------------- EMPLOYEE REMOVAL ----------------

def test_admin_can_remove_employee_assignment(
    client, admin_headers, existing_employee
):
    project = create_project(client, admin_headers)

    client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": existing_employee.id},
        headers=admin_headers
    )

    response = client.delete(
        f"/projects/{project['id']}/assignments/{existing_employee.id}",
        headers=admin_headers
    )

    assert response.status_code == 204


def test_hr_can_remove_employee_assignment(
    client, hr_headers, admin_headers, existing_employee
):
    project = create_project(client, admin_headers)

    client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": existing_employee.id},
        headers=admin_headers
    )

    response = client.delete(
        f"/projects/{project['id']}/assignments/{existing_employee.id}",
        headers=hr_headers
    )

    assert response.status_code == 204


def test_employee_cannot_remove_assignment(
    client, employee_headers, admin_headers, existing_employee
):
    project = create_project(client, admin_headers)

    client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": existing_employee.id},
        headers=admin_headers
    )

    response = client.delete(
        f"/projects/{project['id']}/assignments/{existing_employee.id}",
        headers=employee_headers
    )

    assert response.status_code == 403


def test_remove_nonexistent_assignment_returns_404(
    client, admin_headers, existing_employee
):
    project = create_project(client, admin_headers)

    response = client.delete(
        f"/projects/{project['id']}/assignments/{existing_employee.id}",
        headers=admin_headers
    )

    assert response.status_code == 404


def test_removal_creates_audit_log(
    client, admin_headers, existing_employee, db_session
):
    project = create_project(client, admin_headers)

    client.post(
        f"/projects/{project['id']}/assignments",
        json={"employee_id": existing_employee.id},
        headers=admin_headers
    )

    response = client.delete(
        f"/projects/{project['id']}/assignments/{existing_employee.id}",
        headers=admin_headers
    )

    assert response.status_code == 204

    audit = db_session.query(AuditLog).filter_by(
       resource_type="project_assignment",
       action="REMOVE_ASSIGNMENT"
    ).first()

    assert audit is not None

