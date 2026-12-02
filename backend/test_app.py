from models import User, Posting, Application
from flask_jwt_extended import create_access_token
import pytest
from app import app, db


@pytest.fixture
def client():
    app.config.update(
        TESTING=True,
        JWT_SECRET_KEY="test-secret-key-for-testing-only",
        SQLALCHEMY_DATABASE_URI="sqlite://",
        SQLALCHEMY_ENGINE_OPTIONS={
            "poolclass": __import__(
                "sqlalchemy"
            ).pool.StaticPool
        },
    )

    with app.app_context():
        db.drop_all()
        db.create_all()

        with app.test_client() as client:
            yield client

        db.session.remove()
        db.drop_all()


def test_home_route(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.get_json()["message"] == "API is running"


def test_register_and_login(client):
    register_response = client.post(
        "/register",
        json={
            "name": "Test User",
            "email": "pytest@example.com",
            "password": "testpass123",
            "role": "student",
        },
    )

    assert register_response.status_code == 201

    login_response = client.post(
        "/login",
        json={
            "email": "pytest@example.com",
            "password": "testpass123",
        },
    )

    assert login_response.status_code == 200
    assert "access_token" in login_response.get_json()


def test_register_rejects_short_password(client):
    response = client.post(
        "/register",
        json={
            "name": "Test User2",
            "email": "pytest2@example.com",
            "password": "123",
            "role": "student",
        },
    )

    assert response.status_code == 400


def create_test_user(name, email, role):
    user = User(
        name=name,
        email=email,
        password_hash="test-password-hash",
        role=role
    )
    db.session.add(user)
    db.session.commit()
    return user


def get_auth_headers(user):
    token = create_access_token(identity=str(user.id))
    return {"Authorization": f"Bearer {token}"}


def test_student_cannot_create_posting(client):
    student = create_test_user("Student", "student@test.com", "student")

    response = client.post(
        "/postings",
        headers=get_auth_headers(student),
        json={
            "title": "Python Developer",
            "description": "Python development",
            "company_name": "Test Company"
        }
    )

    assert response.status_code == 403


def test_recruiter_can_create_posting(client):
    recruiter = create_test_user(
        "Recruiter", "recruiter@test.com", "recruiter"
    )

    response = client.post(
        "/postings",
        headers=get_auth_headers(recruiter),
        json={
            "title": "Python Developer",
            "description": "Python development",
            "company_name": "Test Company"
        }
    )

    assert response.status_code == 201


def test_recruiter_cannot_apply_to_posting(client):
    recruiter = create_test_user(
        "Recruiter", "recruiter@test.com", "recruiter"
    )

    response = client.post(
        "/applications",
        headers=get_auth_headers(recruiter),
        json={"posting_id": 1}
    )

    assert response.status_code == 403


def test_student_cannot_access_my_postings(client):
    student = create_test_user("Student", "student@test.com", "student")

    response = client.get(
        "/my-postings",
        headers=get_auth_headers(student)
    )

    assert response.status_code == 403


def test_non_admin_cannot_access_admin_users(client):
    student = create_test_user("Student", "student@test.com", "student")

    response = client.get(
        "/admin/users",
        headers=get_auth_headers(student)
    )

    assert response.status_code == 403


def test_admin_can_access_admin_users(client):
    admin = create_test_user("Admin", "admin@test.com", "admin")

    response = client.get(
        "/admin/users",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200


def test_recruiter_can_update_own_application(client):
    recruiter = create_test_user(
        "Recruiter", "owner@test.com", "recruiter"
    )
    student = create_test_user(
        "Student", "applicant@test.com", "student"
    )

    posting = Posting(
        title="Python Developer",
        description="Python development",
        company_name="Test Company",
        posted_by=recruiter.id
    )
    db.session.add(posting)
    db.session.commit()

    application = Application(
        student_id=student.id,
        posting_id=posting.id
    )
    db.session.add(application)
    db.session.commit()

    response = client.put(
        f"/applications/{application.id}/status",
        headers=get_auth_headers(recruiter),
        json={"status": "shortlisted"}
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "shortlisted"


def test_student_cannot_update_application_status(client):
    student = create_test_user(
        "Student", "student@test.com", "student"
    )

    response = client.put(
        "/applications/1/status",
        headers=get_auth_headers(student),
        json={"status": "accepted"}
    )

    assert response.status_code == 403


def test_recruiter_cannot_update_another_recruiters_application(client):
    recruiter1 = create_test_user(
        "Recruiter One", "recruiter1@test.com", "recruiter"
    )
    recruiter2 = create_test_user(
        "Recruiter Two", "recruiter2@test.com", "recruiter"
    )
    student = create_test_user(
        "Student", "student@test.com", "student"
    )

    posting = Posting(
        title="Java Developer",
        description="Java development",
        company_name="Company A",
        posted_by=recruiter1.id
    )
    db.session.add(posting)
    db.session.commit()

    application = Application(
        student_id=student.id,
        posting_id=posting.id
    )
    db.session.add(application)
    db.session.commit()

    response = client.put(
        f"/applications/{application.id}/status",
        headers=get_auth_headers(recruiter2),
        json={"status": "accepted"}
    )

    assert response.status_code == 403


def test_admin_cannot_set_invalid_posting_status(client):
    admin = create_test_user(
        "Admin", "admin@test.com", "admin"
    )
    recruiter = create_test_user(
        "Recruiter", "recruiter@test.com", "recruiter"
    )

    posting = Posting(
        title="Python Developer",
        description="Python development",
        company_name="Test Company",
        posted_by=recruiter.id
    )
    db.session.add(posting)
    db.session.commit()

    response = client.put(
        f"/admin/postings/{posting.id}/status",
        headers=get_auth_headers(admin),
        json={"status": "random"}
    )

    assert response.status_code == 400


def test_admin_cannot_disable_own_account(client):
    admin = create_test_user(
        "Admin", "admin@test.com", "admin"
    )

    response = client.put(
        f"/admin/users/{admin.id}/toggle-active",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 400
    assert admin.is_active is True


