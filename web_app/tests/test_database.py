from database import connect_database, initialize_database
from security import verify_password
from users_repository import UserRepository


def test_initialize_database_preserves_schema_and_seed_users(tmp_path):
    database_path = str(tmp_path / "isolated-test.db")
    initialize_database(database_path)

    with connect_database(database_path) as connection:
        repository = UserRepository(connection)
        admin = repository.find_by_username_and_role("admin", "admin")

    assert admin is not None
    assert admin["id"] == "user-admin"


def test_initialize_database_seeds_default_users(tmp_path):
    database_path = tmp_path / "colposcreen-test.db"

    initialize_database(str(database_path))

    with connect_database(str(database_path)) as connection:
        repository = UserRepository(connection)
        admin = repository.find_by_username_and_role("admin", "admin")
        doctor = repository.find_by_username_and_role("doctor", "doctor")

    assert admin["id"] == "user-admin"
    assert admin["password_hash"] != "123456"
    assert verify_password("123456", admin["password_hash"]) is True
    assert doctor["id"] == "user-doctor"
    assert doctor["enabled"] is True


def test_initialize_database_uses_environment_seed_passwords(monkeypatch, tmp_path):
    database_path = str(tmp_path / "configured-seeds.db")
    monkeypatch.setenv("COLPOSCREEN_ADMIN_PASSWORD", "admin-production-password")
    monkeypatch.setenv("COLPOSCREEN_DOCTOR_PASSWORD", "doctor-production-password")

    initialize_database(database_path)

    with connect_database(database_path) as connection:
        repository = UserRepository(connection)
        admin = repository.find_by_username_and_role("admin", "admin")
        doctor = repository.find_by_username_and_role("doctor", "doctor")

    assert verify_password("admin-production-password", admin["password_hash"]) is True
    assert verify_password("doctor-production-password", doctor["password_hash"]) is True


def test_initialize_database_preserves_existing_seed_passwords_without_rotation(monkeypatch, tmp_path):
    database_path = str(tmp_path / "preserve-seeds.db")
    initialize_database(database_path)

    monkeypatch.setenv("COLPOSCREEN_ADMIN_PASSWORD", "new-admin-password")
    monkeypatch.setenv("COLPOSCREEN_DOCTOR_PASSWORD", "new-doctor-password")
    initialize_database(database_path)

    with connect_database(database_path) as connection:
        repository = UserRepository(connection)
        admin = repository.find_by_username_and_role("admin", "admin")
        doctor = repository.find_by_username_and_role("doctor", "doctor")

    assert verify_password("123456", admin["password_hash"]) is True
    assert verify_password("123456", doctor["password_hash"]) is True
    assert verify_password("new-admin-password", admin["password_hash"]) is False
    assert verify_password("new-doctor-password", doctor["password_hash"]) is False


def test_initialize_database_rotates_existing_seed_passwords_when_enabled(monkeypatch, tmp_path):
    database_path = str(tmp_path / "rotate-seeds.db")
    initialize_database(database_path)

    monkeypatch.setenv("COLPOSCREEN_ADMIN_PASSWORD", "rotated-admin-password")
    monkeypatch.setenv("COLPOSCREEN_DOCTOR_PASSWORD", "rotated-doctor-password")
    monkeypatch.setenv("COLPOSCREEN_ROTATE_SEED_PASSWORDS", "true")
    initialize_database(database_path)

    with connect_database(database_path) as connection:
        repository = UserRepository(connection)
        admin = repository.find_by_username_and_role("admin", "admin")
        doctor = repository.find_by_username_and_role("doctor", "doctor")

    assert verify_password("rotated-admin-password", admin["password_hash"]) is True
    assert verify_password("rotated-doctor-password", doctor["password_hash"]) is True
    assert verify_password("123456", admin["password_hash"]) is False
    assert verify_password("123456", doctor["password_hash"]) is False


def test_initialize_database_does_not_duplicate_seed_users(tmp_path):
    database_path = tmp_path / "colposcreen-test.db"

    initialize_database(str(database_path))
    initialize_database(str(database_path))

    with connect_database(str(database_path)) as connection:
        count = connection.execute("select count(*) from users").fetchone()[0]

    assert count == 2


def test_initialize_database_seeds_missing_default_user_in_partially_populated_database(tmp_path):
    database_path = tmp_path / "colposcreen-test.db"

    initialize_database(str(database_path))
    with connect_database(str(database_path)) as connection:
        connection.execute("delete from users where id = ?", ("user-doctor",))
        connection.commit()

    initialize_database(str(database_path))

    with connect_database(str(database_path)) as connection:
        repository = UserRepository(connection)
        admin = repository.find_by_id("user-admin")
        doctor = repository.find_by_id("user-doctor")

    assert admin is not None
    assert doctor is not None
    assert doctor["enabled"] is True


def test_repository_can_disable_and_find_user(tmp_path):
    database_path = tmp_path / "colposcreen-test.db"
    initialize_database(str(database_path))

    with connect_database(str(database_path)) as connection:
        repository = UserRepository(connection)
        disabled = repository.set_enabled("user-doctor", False)
        found = repository.find_by_id("user-doctor")

    assert disabled["enabled"] is False
    assert found["enabled"] is False
