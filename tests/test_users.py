import pytest 
from fastapi.testclient import TestClient 
from sqlalchemy import create_engine 
from sqlalchemy.orm import sessionmaker 
from sqlalchemy.pool import StaticPool
 
from app.main import app, get_db 
from app.models import Base 
 
TEST_DB_URL = "sqlite+pysqlite:///:memory:" 
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool) 
TestingSessionLocal = sessionmaker(bind=engine, expire_on_commit=False) 
Base.metadata.create_all(bind=engine) 
 
@pytest.fixture 
def client(): 
    def override_get_db(): 
        db = TestingSessionLocal() 
        try: 
            yield db 
        finally: 
            db.close() 
    app.dependency_overrides[get_db] = override_get_db 
    with TestClient(app) as c: 
        # hand the client to the test 
        yield c 
        # --- teardown happens when the 'with' block exits --- 

#------------- User Unit Tests ------------------
 
def test_patch_user_partial_update_success(client):
    create = client.post(
        "/api/users",
        json={"name": "Alice", "email": "alice@ex.com", "age": 30, "student_id": "S1111111"},
    )
    assert create.status_code == 201, create.text
    u = create.json()  # <-- parse JSON body

    r = client.patch(f"/api/users/{u['id']}", json={"name": "Alice Updated"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["id"] == u["id"]
    assert body["name"] == "Alice Updated"
    assert body["email"] == "alice@ex.com"     # unchanged
    assert body["student_id"] == "S1111111"    # unchanged

def test_put_user_full_update_success(client):
    create = client.post(
        "/api/users",
        json={"name": "Dan", "email": "d@ex.com", "age": 22, "student_id": "S4444444"},
    )
    assert create.status_code == 201, create.text
    u = create.json()

    payload = {
        "name": "Mike",
        "email": "mike@gmail.com",
        "age": 25,
        "student_id": "S5555555",
    }
    r = client.put(f"/api/users/{u['id']}", json=payload)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == "Mike"
    assert body["email"] == "mike@gmail.com"
    assert body["age"] == 25
    assert body["student_id"] == "S5555555"

def test_put_user_not_found(client):
    payload = {
        "name": "Ghost",
        "email": "ghost@ex.com",
        "age": 21,
        "student_id": "S7777777",
    }
    r = client.put("/api/users/424242", json=payload)
    assert r.status_code == 404
    assert r.json()["detail"] == "User not found"

#-------------- Project Unit Tests ----------------

def _create_owner(client, name="Owner", email="owner@ex.com", age=28, sid="S7654321"):
    r = client.post(
        "/api/users",
        json={"name": name, "email": email, "age": age, "student_id": sid},
    )
    assert r.status_code == 201, r.text
    return r.json()

def create_project(client):
    # assuming you have POST /api/projects with ProjectCreate schema
    r = client.post("/api/projects",
        json={"name": "CICD2", "description": "Micro Service Project", "owner_id": "1"},
    )
    assert r.status_code in (200, 201)

def test_create_project(client):
    owner = _create_owner(client)
    r = client.post(
        "/api/projects",
        json={"name": "CICD2", "description": "Micro Service Project", "owner_id": owner["id"]},
    )
    assert r.status_code in (200, 201), r.text
    p = r.json()
    assert p["id"] > 0
    assert p["name"] == "CICD2"
    assert p["description"] == "Micro Service Project"
    assert p["owner_id"] == owner["id"]

def test_put_project_full_update_success(client):
    owner1 = _create_owner(client, name="OwA", email="owa@ex.com", sid="S4141414")
    owner2 = _create_owner(client, name="OwB", email="owb@ex.com", sid="S5151515")

    create = client.post(
        "/api/projects",
        json={"name": "P-A", "description": "A", "owner_id": owner1["id"]},
    )
    assert create.status_code in (200, 201), create.text
    p = create.json()

    payload = {"name": "P-A2", "description": "A2", "owner_id": owner2["id"]}
    r = client.put(f"/api/projects/{p['id']}", json=payload)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == "P-A2"
    assert body["description"] == "A2"
    assert body["owner_id"] == owner2["id"]

def test_patch_project_partial_update_success(client):
    owner = _create_owner(client, name="Ow1", email="ow1@ex.com", sid="S1111112")
    create = client.post(
        "/api/projects",
        json={"name": "Proj1", "description": "desc1", "owner_id": owner["id"]},
    )
    assert create.status_code in (200, 201), create.text
    p = create.json()

    r = client.patch(f"/api/projects/{p['id']}", json={"description": "newdesc"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["id"] == p["id"]
    assert body["name"] == "Proj1"              # unchanged
    assert body["description"] == "newdesc"     # changed
    assert body["owner_id"] == owner["id"]