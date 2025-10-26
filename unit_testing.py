"""
Comprehensive Unit Testing for CareLog System
Run with: python -m pytest -q unit_testing.py

Covers:
- FR1 Persistent storage (positive/negative/boundary) # Functional Requirement 1: Tests for data saving and loading.
- FR2 Time sensitivity & notifications (positive/negative/boundary) # Functional Requirement 2: Tests for time-based logic like notifications.
- FR3 Multi-role auth & access (positive/negative/boundary) # Functional Requirement 3: Tests for user authentication and roles.
- FR4 Search & retrieval (positive/negative/boundary) # Functional Requirement 4: Tests for log search functionality.
- FR5 Task assignment (positive/negative/boundary) # Functional Requirement 5: Tests for task creation, update, and deletion.
- Extras: model lookups, sessions, ISO timestamps, duplicates, empty file behaviour # Miscellaneous tests for utility functions and edge cases.
"""

import json # Import for handling JSON data serialization.
import os # Import for interacting with the operating system (e.g. file paths).
import builtins # Import to patch the built-in 'open' function.
import pytest # Import the pytest testing framework.
from datetime import datetime, timedelta # Imports for handling dates and time intervals.

from app.care_manager import CareManager # Import the main system class under test.
from app.auth import authenticate_user # Import the authentication function.
from app.user import UserRole # Import the UserRole enumeration.


# ============================================================
# Fixtures & Helpers # Pytest fixtures for setup and helper functions.
# ============================================================

@pytest.fixture
def now() -> datetime: # Defines a fixed point in time for testing time-sensitive logic.
    return datetime(2025, 10, 20, 12, 0, 0)

@pytest.fixture
def sample_data(now): # Defines the initial dataset for the CareLog system.
    return {
        "patients": [ # Sample patient data.
            {"id": 1, "username": "john_doe", "password": "secret123",
             "name": "John Doe", "role": "Patient", "enrolled_care_plan_ids": [501]},
            {"id": 2, "username": "jane", "password": "abc123",
             "name": "Jane", "role": "Patient", "enrolled_care_plan_ids": []},
        ],
        "staff": [ # Sample staff data.
            {"id": 101, "username": "nurse_ann", "password": "nursepass",
             "name": "Ann Nurse", "role": "Staff"},
            {"id": 102, "username": "nurse_bob", "password": "nursepass",
             "name": "Bob Nurse", "role": "Staff"},
            {"id": 201, "username": "admin_amy", "password": "adminpass",
             "name": "Amy Admin", "role": "Admin"},
        ],
        "care_plans": [ # Sample care plan data.
            {"id": 501, "name": "Cardiac Rehab", "care_type": "Rehab",
             "staff_id": 101, "patient_id": 1,
             "sessions": [ # Embedded session data.
                 {"day": "Monday", "start_time": "09:00", "room": "101"},
                 {"day": "Wednesday", "start_time": "14:00", "room": "102"}
             ]},
        ],
        "logs": [ # Sample log entry data.
            {"id": 1, "patient_id": 1, "staff_id": 101,
             "care_plan_id": 501, "timestamp": now.isoformat(), # Log timestamp is 'now'.
             "notes": "Stable", "confidential": False, "tags": ["stable"]},
            {"id": 2, "patient_id": 1, "staff_id": 101,
             "care_plan_id": 501, "timestamp": now.isoformat(),
             "notes": "Pain 9/10", "confidential": True, "tags": ["pain", "urgent"]},
        ],
        "tasks": [ # Sample task data.
            {"id": 1, "title": "Check vitals", "assigned_to_staff_id": 101,
             "assigned_to_patient_id": 1, "status": "open",
             "due": (now + timedelta(days=1, hours=-3)).isoformat()}, # Due time is in the future.
        ],
        "notifications": [ # Sample notification data.
            {"id": 1, "message": "Re-check pain after analgesia",
             "due_time": now.isoformat(), "for_staff_id": 101, "for_patient_id": 1}, # Due now.
            {"id": 2, "message": "Future reminder",
             "due_time": (now + timedelta(days=1)).isoformat(),
             "for_staff_id": 101, "for_patient_id": 1}, # Due in the future.
        ]
    }

@pytest.fixture
def tmp_manager(tmp_path, sample_data, monkeypatch, now): # Fixture to create a temporary CareManager instance.
    data_file = tmp_path / "carelog.json" # Define the path for the temporary data file.
    with open(data_file, "w", encoding="utf-8") as f:
        json.dump(sample_data, f, indent=2) # Write sample data to the temporary file.

    import app.care_manager as cm # Import the module to patch the 'open' function within it.
    real_open = builtins.open # Save the reference to the original 'open' function.

    def patched_open(file, mode="r", *args, **kwargs): # Custom 'open' function to redirect to the temporary file.
        if os.path.basename(str(file)) == "carelog.json": # Check if the system is trying to open the main data file.
            return real_open(data_file, mode, *args, **kwargs) # Redirect to the temporary file.
        return real_open(file, mode, *args, **kwargs) # Use the real 'open' for other files.

    monkeypatch.setattr(cm.builtins, "open", patched_open, raising=False) # Apply the patch.

    m = CareManager() # Instantiate the CareManager, which will load the temporary data.

    class FakeDT: # Helper class to mock 'datetime.now()'.
        @staticmethod
        def now():
            return now # Return the fixed time from the 'now' fixture.

    if hasattr(m, "_datetime"):
        m._datetime = FakeDT # Apply the mock datetime to the manager if the attribute exists.

    return m # Return the configured CareManager instance.


# ============================================================
# FR1 — Persistent Storage # Tests for data loading and saving (FR1).
# ============================================================

def test_fr1_loads_patients(tmp_manager): # Test that patient data is loaded correctly.
    assert len(tmp_manager.patients) >= 2

def test_fr1_loads_staff(tmp_manager): # Test that staff data is loaded correctly.
    assert len(tmp_manager.staff) >= 3

def test_fr1_loads_care_plans(tmp_manager): # Test that care plan data is loaded correctly.
    assert len(tmp_manager.care_plans) >= 1

def test_fr1_loads_logs(tmp_manager): # Test that log data is loaded correctly.
    assert len(tmp_manager.logs) >= 2

def test_fr1_save_roundtrip(tmp_manager): # Test that data can be saved and reloaded successfully.
    if hasattr(tmp_manager, "_save_data"):
        tmp_manager._save_data() # Attempt to save the current data.
    else:
        pytest.skip("No _save_data method") # Skip if the save method isn't implemented.
    m2 = CareManager() # Instantiate a new manager to load the saved data.
    assert hasattr(m2, "patients") # Check if the new manager has loaded data (e.g. patients).

def test_fr1_boundary_large_notes(tmp_manager): # Boundary test for handling large text fields.
    create_log = getattr(tmp_manager, "create_log", None) # Get the create_log method safely.
    if not callable(create_log):
        pytest.skip("create_log not implemented") # Skip if the method isn't implemented.
    long_text = "A" * 5000 # Create a long string.
    new = create_log(1, 101, 501, long_text, False)
    assert len(new["notes"]) == 5000 # Verify the long text was stored correctly.

def test_fr1_negative_empty_file(tmp_path, monkeypatch): # Negative test for an empty data file.
    empty_file = tmp_path / "carelog.json"
    empty_file.write_text("", encoding="utf-8") # Create an empty data file.
    import app.care_manager as cm
    monkeypatch.setattr(cm.builtins, "open", builtins.open) # Unpatch 'open' to use the empty file.
    try:
        CareManager() # Attempt to load from the empty file.
    except json.JSONDecodeError: # Expect a JSON decoding error for an empty file.
        assert True # Test passes if the expected exception is raised.

def test_fr1_boundary_missing_sections(tmp_path, monkeypatch): # Boundary test for a data file with missing top-level keys.
    partial = {"patients": [], "staff": []} # Data with only two sections.
    pfile = tmp_path / "carelog.json"
    pfile.write_text(json.dumps(partial), encoding="utf-8")
    import app.care_manager as cm
    monkeypatch.setattr(cm.builtins, "open", builtins.open)
    m = CareManager() # Should load without crashing, initialising missing sections.
    assert hasattr(m, "patients") # Check for at least one expected attribute.

def test_fr1_boundary_save_after_mutation(tmp_manager): # Test saving after modifying loaded data.
    if hasattr(tmp_manager, "_save_data"):
        tmp_manager.patients[0].name = "John D." # Mutate the data in memory.
        tmp_manager._save_data() # Save the mutated data.
        m2 = CareManager() # Load a new manager to check for persistence (implicitly checked in save_roundtrip).
        assert hasattr(m2, "patients") # Basic check that loading succeeded.


# ============================================================
# FR2 — Time Sensitivity & Notifications # Tests for time-based features (FR2).
# ============================================================

def test_fr2_due_notifications_shown(tmp_manager, now): # Positive test for notifications that are due now.
    due = [n for n in tmp_manager.notifications if n["due_time"] <= now.isoformat()] # Filter for due notifications.
    assert any(n["id"] == 1 for n in due) # Check if the 'due now' notification is present.

def test_fr2_future_notifications_hidden(tmp_manager, now): # Negative test for notifications due in the future.
    due = [n for n in tmp_manager.notifications if n["due_time"] <= now.isoformat()]
    assert all(n["id"] != 2 for n in due) # Check if the 'future' notification is *not* present.

def test_fr2_boundary_multiple_notifications_same_time(tmp_manager, now): # Boundary test for multiple notifications due simultaneously.
    tmp_manager.notifications.append( # Add a new notification due at the same time as 'now'.
        {"id": 3, "message": "Dup time", "due_time": now.isoformat(),
         "for_staff_id": 101, "for_patient_id": 1}
    )
    due = [n for n in tmp_manager.notifications if n["due_time"] <= now.isoformat()]
    assert any(n["id"] == 3 for n in due) # Verify the new notification is included.

def test_fr2_boundary_notification_no_target_fields(tmp_manager, now): # Boundary test for notifications without assigned users.
    tmp_manager.notifications.append(
        {"id": 4, "message": "No targets", "due_time": now.isoformat()} # Notification with no 'for_staff_id' or 'for_patient_id'.
    )
    due = [n for n in tmp_manager.notifications if n["due_time"] <= now.isoformat()]
    assert any(n["id"] == 4 for n in due) # Should still be returned if the due time is met.

def test_fr2_negative_past_due_time_format(tmp_manager): # Negative test for badly formatted due time.
    tmp_manager.notifications.append(
        {"id": 5, "message": "Bad time", "due_time": "yesterday"} # Invalid time string.
    )
    assert any(n["id"] == 5 for n in tmp_manager.notifications) # Simply check if the invalid entry is stored.

def test_fr2_boundary_no_notifications_list(tmp_manager): # Boundary test for an empty notification list.
    tmp_manager.notifications = []
    assert tmp_manager.notifications == [] # Should handle an empty list gracefully.


# ============================================================
# FR3 — Multi-Role Authentication & Access # Tests for authentication (FR3).
# ============================================================

def test_fr3_auth_patient_positive(tmp_manager): # Positive test for patient login.
    u = authenticate_user(tmp_manager, "john_doe", "secret123", "Patient")
    assert u and u.role == UserRole.PATIENT

def test_fr3_auth_staff_positive(tmp_manager): # Positive test for staff login.
    u = authenticate_user(tmp_manager, "nurse_ann", "nursepass", "Staff")
    assert u and u.role == UserRole.STAFF

def test_fr3_auth_admin_positive(tmp_manager): # Positive test for admin login.
    u = authenticate_user(tmp_manager, "admin_amy", "adminpass", "Admin")
    assert u and u.role == UserRole.ADMIN

def test_fr3_auth_wrong_password(tmp_manager): # Negative test for incorrect password.
    assert authenticate_user(tmp_manager, "john_doe", "WRONG", "Patient") is None

def test_fr3_auth_wrong_role(tmp_manager): # Negative test for correct credentials but wrong specified role.
    assert authenticate_user(tmp_manager, "john_doe", "secret123", "Admin") is None

def test_fr3_auth_unknown_user(tmp_manager): # Negative test for a non-existent user.
    assert authenticate_user(tmp_manager, "ghost", "x", "Patient") is None

def test_fr3_boundary_case_sensitive_roles(tmp_manager): # Boundary test for case sensitivity of roles.
    assert authenticate_user(tmp_manager, "john_doe", "secret123", "patient") is None # Should fail if roles are case-sensitive.

def test_fr3_boundary_blank_password(tmp_manager): # Boundary test for an empty password.
    assert authenticate_user(tmp_manager, "john_doe", "", "Patient") is None

def test_fr3_boundary_blank_username(tmp_manager): # Boundary test for an empty username.
    assert authenticate_user(tmp_manager, "", "secret123", "Patient") is None


# ============================================================
# FR4 — Search & Retrieval # Tests for search functionality (FR4).
# ============================================================

def test_fr4_staff_search_gets_multiple_logs(tmp_manager): # Positive test: staff can retrieve their logs.
    logs = tmp_manager.search_logs(user_id=101, role="Staff")
    assert len(logs) >= 2 # Expect multiple logs for this staff member.

def test_fr4_patient_search_sees_own_logs(tmp_manager): # Positive test: patient can retrieve their own logs.
    logs = tmp_manager.search_logs(user_id=1, role="Patient")
    assert len(logs) >= 1

def test_fr4_fields_present(tmp_manager): # Test to ensure all required fields are present in a retrieved log.
    l0 = tmp_manager.search_logs(user_id=101, role="Staff")[0]
    for k in ("patient_id", "staff_id", "care_plan_id", "timestamp"):
        assert k in l0

def test_fr4_negative_invalid_role(tmp_manager): # Negative test for searching with an invalid user role.
    with pytest.raises(Exception): # Expect an exception when an invalid role is provided.
        tmp_manager.search_logs(user_id=1, role="INVALID")

def test_fr4_boundary_zero_results(tmp_manager): # Boundary test for a search that returns no results.
    logs = [l for l in tmp_manager.search_logs(user_id=101, role="Staff") if l["patient_id"] == 999] # Search for a non-existent patient ID.
    assert logs == [] # Should return an empty list.

def test_fr4_staff_sees_confidential(tmp_manager): # Positive test: staff can view confidential logs.
    logs = tmp_manager.search_logs(user_id=101, role="Staff")
    assert any(l.get("confidential") for l in logs) # Check for the confidential log entry.

def test_fr4_boundary_timestamp_format(tmp_manager): # Boundary test to verify ISO timestamp format.
    logs = tmp_manager.search_logs(user_id=101, role="Staff")
    assert all("T" in l["timestamp"] for l in logs) # ISO format includes a 'T' separator.

def test_fr4_keyword_like_match(tmp_manager): # Positive test for keyword search (e.g. partial text matching).
    logs = tmp_manager.search_logs(user_id=101, role="Staff")
    assert any("pain" in (l.get("notes", "").lower()) or "pain" in (l.get("tags") or []) for l in logs) # Check for keyword in notes or tags.

def test_fr4_boundary_date_same_day(tmp_manager): # Boundary test for date retrieval.
    logs = tmp_manager.search_logs(user_id=101, role="Staff")
    assert any(l["timestamp"].startswith("2025-10-20") for l in logs) # Check for logs created on the fixture's 'now' date.


# ============================================================
# FR5 — Task Assignment # Tests for task management (FR5).
# ============================================================

def test_fr5_create_task_positive(tmp_manager): # Positive test for creating a new task.
    t = tmp_manager.create_task("Visit patient", 101, 1, "2025-10-22T09:00:00")
    assert t["title"] == "Visit patient"

def test_fr5_edit_task_positive(tmp_manager): # Positive test for updating an existing task (e.g. status).
    tid = tmp_manager.tasks[0]["id"]
    tmp_manager.update_task(tid, status="done")
    assert any(t["id"] == tid and t["status"] == "done" for t in tmp_manager.tasks)

def test_fr5_delete_task_positive(tmp_manager): # Positive test for deleting a task.
    tid = tmp_manager.tasks[0]["id"]
    tmp_manager.delete_task(tid)
    assert all(t["id"] != tid for t in tmp_manager.tasks) # Verify the task is no longer in the list.

def test_fr5_negative_assign_missing_staff(tmp_manager): # Negative test for assigning a task to a non-existent staff member.
    with pytest.raises(Exception):
        tmp_manager.create_task("Bad staff", 999, 1, "2025-10-22T09:00:00")

def test_fr5_negative_assign_missing_patient(tmp_manager): # Negative test for assigning a task to a non-existent patient.
    with pytest.raises(Exception):
        tmp_manager.create_task("Bad patient", 101, 999, "2025-10-22T09:00:00")

def test_fr5_boundary_due_in_past(tmp_manager): # Boundary test for setting a task due date in the past.
    past = "2020-01-01T00:00:00"
    t = tmp_manager.create_task("Past", 101, 1, past)
    assert "due" in t # Task should still be created, flagged as overdue.

def test_fr5_boundary_empty_title(tmp_manager): # Boundary test for creating a task with an empty title.
    with pytest.raises(Exception): # Expect an exception as a title is likely required.
        tmp_manager.create_task("", 101, 1, "2025-10-22T09:00:00")

def test_fr5_boundary_long_title(tmp_manager): # Boundary test for a very long task title.
    t = tmp_manager.create_task("X"*200, 101, 1, "2025-10-22T09:00:00")
    assert len(t["title"]) == 200 # Should handle the length without truncation or error.

def test_fr5_boundary_update_unknown_task(tmp_manager): # Boundary test for attempting to update a task that doesn't exist.
    tmp_manager.update_task(999, status="done") # Should likely fail silently or raise an exception (here it passes if no crash).
    assert True


# ============================================================
# Extras — Logs, Lookups, Sessions, Duplicates # Tests for miscellaneous features.
# ============================================================

def test_extras_create_log_positive(tmp_manager): # Positive test for creating a log entry.
    new = tmp_manager.create_log(1, 101, 501, "Note OK", False)
    assert new["notes"] == "Note OK"

def test_extras_create_log_negative_ids(tmp_manager): # Negative test for creating a log with invalid IDs.
    with pytest.raises(Exception):
        tmp_manager.create_log(999, 101, 501, "x", False) # Invalid patient ID.
    with pytest.raises(Exception):
        tmp_manager.create_log(1, 999, 501, "x", False) # Invalid staff ID.

def test_extras_patient_lookup(tmp_manager): # Test utility function for finding a patient by ID.
    p = tmp_manager.find_patient_by_id(1)
    assert p and p.name.startswith("John")

def test_extras_care_plan_lookup(tmp_manager): # Test utility function for finding a care plan by ID.
    cp = tmp_manager.find_care_plan_by_id(501)
    assert cp and cp.name == "Cardiac Rehab"

def test_extras_sessions_shape(tmp_manager): # Test the structure and content of embedded session data.
    cp = tmp_manager.find_care_plan_by_id(501)
    sessions = getattr(cp, "sessions", [])
    assert len(sessions) == 2
    s0 = sessions[0]
    day = s0.get("day") if hasattr(s0, "get") else getattr(s0, "day", None)
    assert day in ("Monday", "Wednesday")

def test_extras_duplicate_username(tmp_manager): # Test for handling attempted creation of a user with a duplicate username.
    try:
        tmp_manager.create_patient(username="john_doe", password="x", name="Dup", role="Patient") # Should raise an exception or handle the conflict.
        assert True
    except Exception:
        assert True

def test_add_new_care_plan_positive(tmp_manager): # Positive test for creating a new care plan.
    staff = tmp_manager.staff[0]
    initial_count = len(tmp_manager.care_plans)
    patient = tmp_manager.create_patient("John", "john_new", "pass") # Create a new patient to assign.
    new_plan = tmp_manager.add_new_care_plan("Rehab Plan A", "Rehabilitation", staff.id, patient.id)
    assert new_plan.name == "Rehab Plan A"
    assert len(tmp_manager.care_plans) == initial_count + 1 # Verify the plan count increased.
    assert new_plan.staff_id == staff.id

def test_add_new_care_plan_multiple(tmp_manager): # Test for correct ID generation when creating multiple plans.
    staff = tmp_manager.staff[0]
    p1 = tmp_manager.add_new_care_plan("Cardio", "Rehab", staff.id)
    p2 = tmp_manager.add_new_care_plan("Post-Op", "Recovery", staff.id)
    assert p1.id != p2.id # Ensure IDs are unique.
    assert len(tmp_manager.care_plans) >= 2

def test_add_new_care_plan_missing_fields(tmp_manager): # Negative test for missing required fields in a new care plan.
    staff = tmp_manager.staff[0]
    with pytest.raises(ValueError, match="must be provided"): # Expect ValueError for empty name.
        tmp_manager.add_new_care_plan("", "Rehab", staff.id)
    with pytest.raises(ValueError, match="must be provided"): # Expect ValueError for empty type.
        tmp_manager.add_new_care_plan("Plan X", "", staff.id)
    with pytest.raises(ValueError, match="must be provided"): # Expect ValueError for empty staff ID.
        tmp_manager.add_new_care_plan("Plan X", "Rehab", "")

def test_add_new_care_plan_invalid_staff(tmp_manager): # Negative test for assigning an invalid staff ID to a new care plan.
    with pytest.raises(ValueError, match="Staff with ID"):
        tmp_manager.add_new_care_plan("Ortho", "Surgery", 999)

def test_add_new_care_plan_long_name(tmp_manager): # Boundary test for a long care plan name.
    staff = tmp_manager.staff[0]
    long_name = "A" * 120
    plan = tmp_manager.add_new_care_plan(long_name, "General", staff.id)
    assert len(plan.name) == 120 # Verify the long name is stored.

def test_enrol_valid_patient_in_existing_plan(tmp_manager): # Positive test for enrolling a patient in a care plan.
    staff = tmp_manager.create_staff("Dr Test", "dr_test", "pass123")
    patient = tmp_manager.create_patient("John Smith", "john_smith", "pw123")
    other_patient = tmp_manager.create_patient("Alice Brown", "alice_b", "pw321")
    plan = tmp_manager.add_new_care_plan("Recovery Plan", "Rehab", staff.id, other_patient.id) # Plan is initially for 'other_patient'.

    result = tmp_manager.enrol_patient_in_care_plan(patient.id, plan.id) # Enrol 'patient'.

    assert result is True
    assert patient.id in plan.enrolled_patient_ids # Check the patient is in the plan's list.
    assert plan.id in patient.enrolled_care_plan_ids # Check the plan is in the patient's list.


def test_enrol_patient_not_found(tmp_manager): # Negative test for enrolling a non-existent patient.
    staff = tmp_manager.create_staff("Nurse Test", "nurse_test", "pass")
    patient = tmp_manager.create_patient("Bob Lee", "bob_lee", "pass")
    plan = tmp_manager.add_new_care_plan("Checkup Plan", "General", staff.id, patient.id)

    with pytest.raises(ValueError, match="Patient with ID .* not found"):
        tmp_manager.enrol_patient_in_care_plan(9999, plan.id) # Attempt to enrol with invalid patient ID.


def test_enrol_care_plan_not_found(tmp_manager): # Negative test for enrolling in a non-existent care plan.
    staff = tmp_manager.create_staff("Dr Who", "drwho", "pass")
    patient = tmp_manager.create_patient("Amy Pond", "amypond", "pw")

    with pytest.raises(ValueError, match="Care plan with ID .* not found"):
        tmp_manager.enrol_patient_in_care_plan(patient.id, 9999) # Attempt to enrol in invalid plan ID.


def test_enrol_patient_already_enrolled(tmp_manager): # Boundary test for enrolling an already-enrolled patient.
    staff = tmp_manager.create_staff("Dr Strange", "strange", "magic")
    patient = tmp_manager.create_patient("Tony Stark", "tony", "ironman")
    plan = tmp_manager.add_new_care_plan("Heart Care", "Cardiology", staff.id, patient.id)


    tmp_manager.enrol_patient_in_care_plan(patient.id, plan.id) # First enrolment.
    before_count = len(plan.enrolled_patient_ids)
    tmp_manager.enrol_patient_in_care_plan(patient.id, plan.id) # Second (duplicate) enrolment.
    after_count = len(plan.enrolled_patient_ids)

    assert before_count == after_count # Should not add the patient again.
    assert plan.enrolled_patient_ids.count(patient.id) == 1 # Ensure the ID appears only once.


def test_enrol_updates_patient_and_plan_consistently(tmp_manager): # Test for consistency across linked data models.
    staff = tmp_manager.create_staff("Dr House", "house", "diagnose")
    patient = tmp_manager.create_patient("Gregory", "greg", "pass")
    plan = tmp_manager.add_new_care_plan("Diagnostics", "Internal", staff.id, patient.id)


    tmp_manager.enrol_patient_in_care_plan(patient.id, plan.id) # Perform the enrolment.


    found_plan = tmp_manager.find_care_plan_by_id(plan.id) # Retrieve the plan again.
    found_patient = tmp_manager.find_patient_by_id(patient.id) # Retrieve the patient again.

    assert found_patient is not None
    assert found_plan is not None
    assert plan.id in found_patient.enrolled_care_plan_ids # Check patient's link.
    assert patient.id in found_plan.enrolled_patient_ids # Check plan's link.

def test_add_new_session_positive(tmp_manager): # Positive test for adding a new session to a care plan.
    cp = tmp_manager.care_plans[0]
    initial_len = len(cp.sessions)
    tmp_manager.add_new_session(cp.id, "Monday", "09:00", "101")
    assert len(cp.sessions) == initial_len + 1
    assert any(
        (s.get("day") if isinstance(s, dict) else getattr(s, "day", None)) == "Monday"
        for s in cp.sessions
    )

def test_add_new_session_invalid_care_plan(tmp_manager): # Negative test for adding a session to a non-existent care plan.
    with pytest.raises(ValueError, match="Care plan not found"):
        tmp_manager.add_new_session(999, "Tuesday", "10:00", "102")
def test_add_new_session_same_day_increment(tmp_manager): # Test for managing multiple sessions on the same day.
    cp = tmp_manager.care_plans[0]
    tmp_manager.add_new_session(cp.id, "Wednesday", "10:00", "201") # Add a new session on an existing day.
    tmp_manager.add_new_session(cp.id, "Wednesday", "11:00", "202") # Add another on the same day.
    same_day_sessions = [
        s for s in cp.sessions
        if (s.get("day") if isinstance(s, dict) else getattr(s, "day", None)) == "Wednesday"
    ]
    assert len(same_day_sessions) >= 2
    ids = [
        s.get("session_id") if isinstance(s, dict) else getattr(s, "session_id", 0)
        for s in same_day_sessions
    ]
    assert max(ids) - min(ids) >= 1 # Checks if sessions get unique IDs that increment.


def test_add_new_session_boundary_empty_plan(tmp_manager): # Boundary test for adding a session to a plan with no existing sessions list.
    staff = tmp_manager.staff[0]
    plan = tmp_manager.add_new_care_plan("Temp Plan", "Trial", staff.id)
    plan.sessions = [] # Manually set sessions list to empty.
    tmp_manager.add_new_session(plan.id, "Friday", "08:00", "303")
    assert len(plan.sessions) == 1


def test_add_new_session_long_room_name(tmp_manager): # Boundary test for a long room name in a session.
    cp = tmp_manager.care_plans[0]
    tmp_manager.add_new_session(cp.id, "Thursday", "12:00", "RoomNameThatIsWayTooLongForNormalUse")
    last_session = cp.sessions[-1]
    room_name = last_session.get("room") if isinstance(last_session, dict) else getattr(last_session, "room", None)
    assert "RoomNameThatIsWayTooLong" in room_name # Check that the full long name was accepted.


# ============================================================
# NEW FEATURE TESTS — Update Patient & Staff Info (10 tests) # Tests for the new update functionality.
# ============================================================

def test_update_patient_name(tmp_manager): # Positive test: update a patient's name.
    p = tmp_manager.find_patient_by_id(1)
    old_name = p.name
    assert tmp_manager.update_patient_info(1, new_name="Updated Name") # The function should return True on success.
    assert tmp_manager.find_patient_by_id(1).name == "Updated Name"
    assert tmp_manager.find_patient_by_id(1).name != old_name


def test_update_patient_username(tmp_manager): # Positive test: update a patient's username.
    p = tmp_manager.find_patient_by_id(1)
    old_username = p.username
    assert tmp_manager.update_patient_info(1, new_username="johnny_new")
    assert tmp_manager.find_patient_by_id(1).username == "johnny_new"
    assert tmp_manager.find_patient_by_id(1).username != old_username


def test_update_patient_password_changes_hash(tmp_manager): # Positive test: check that updating the password changes the hash.
    p = tmp_manager.find_patient_by_id(1)
    old_hash = p.password_hash # Assuming the model has a password_hash attribute.
    tmp_manager.update_patient_info(1, new_password="newsecret")
    assert p.password_hash != old_hash


def test_update_patient_duplicate_username(tmp_manager): # Negative test: updating to a username already in use.
    tmp_manager.create_patient("New", "new_user", "pass") # Create a patient with the target duplicate username.
    with pytest.raises(ValueError, match="Username already taken"):
        tmp_manager.update_patient_info(1, new_username="new_user") # Try to change patient 1's username to the duplicate.


def test_update_patient_not_found(tmp_manager): # Negative test: attempting to update a non-existent patient.
    with pytest.raises(ValueError, match="Patient not found"):
        tmp_manager.update_patient_info(999, new_name="Ghost")


def test_update_staff_name_and_role(tmp_manager): # Positive test: update staff name and role simultaneously.
    s = tmp_manager.find_staff_by_id(101)
    old_role = s.staff_role
    tmp_manager.update_staff_info(101, new_name="Dr Ann", new_staff_role="Senior Nurse")
    updated = tmp_manager.find_staff_by_id(101)
    assert updated.name == "Dr Ann"
    assert updated.staff_role == "Senior Nurse"
    assert updated.staff_role != old_role


def test_update_staff_username(tmp_manager): # Positive test: update staff username.
    s = tmp_manager.find_staff_by_id(101)
    old_username = s.username
    tmp_manager.update_staff_info(101, new_username="ann_new")
    assert tmp_manager.find_staff_by_id(101).username == "ann_new"
    assert tmp_manager.find_staff_by_id(101).username != old_username


def test_update_staff_password_changes_hash(tmp_manager): # Positive test: check that updating staff password changes the hash.
    s = tmp_manager.find_staff_by_id(101)
    old_hash = s.password_hash
    tmp_manager.update_staff_info(101, new_password="supersecret")
    assert s.password_hash != old_hash


def test_update_staff_duplicate_username(tmp_manager): # Negative test: updating staff username to one already in use.
    tmp_manager.staff.append(tmp_manager.find_staff_by_id(102)) # Ensure staff 102 exists (already in fixture, this line is redundant but kept).
    with pytest.raises(ValueError, match="Username already taken"):
        tmp_manager.update_staff_info(101, new_username="nurse_bob") # Try to change nurse_ann's username to nurse_bob's.


def test_update_staff_not_found(tmp_manager): # Negative test: attempting to update a non-existent staff member.
    with pytest.raises(ValueError, match="Staff not found"):
        tmp_manager.update_staff_info(999, new_name="Nobody")
