from app.extensions import db
from app.models.batch import Batch, HospitalResult


def test_batch_to_dict_includes_all_required_fields(app):
    with app.app_context():
        batch = Batch(
            batch_id="test-uuid-1234",
            total_hospitals=3,
            processed_hospitals=2,
            failed_hospitals=1,
            processing_time_seconds=2.5,
            batch_activated=False,
            status="partial",
        )
        db.session.add(batch)
        db.session.commit()

        result = batch.to_dict()

    assert result["batch_id"] == "test-uuid-1234"
    assert result["total_hospitals"] == 3
    assert result["processed_hospitals"] == 2
    assert result["failed_hospitals"] == 1
    assert result["processing_time_seconds"] == 2.5
    assert result["batch_activated"] is False
    assert result["status"] == "partial"
    assert "created_at" in result
    assert isinstance(result["hospitals"], list)


def test_batch_to_dict_hospitals_list_reflects_results(app):
    with app.app_context():
        batch = Batch(
            batch_id="test-uuid-5678",
            total_hospitals=1,
            processed_hospitals=1,
            failed_hospitals=0,
            processing_time_seconds=1.0,
            batch_activated=True,
            status="completed",
        )
        db.session.add(batch)
        db.session.flush()

        result_row = HospitalResult(
            batch_id="test-uuid-5678",
            row_number=1,
            hospital_id=42,
            name="Test Hospital",
            status="created_and_activated",
            error=None,
        )
        db.session.add(result_row)
        db.session.commit()

        result = batch.to_dict()

    assert len(result["hospitals"]) == 1
    assert result["hospitals"][0]["row"] == 1
    assert result["hospitals"][0]["hospital_id"] == 42
    assert result["hospitals"][0]["name"] == "Test Hospital"
    assert result["hospitals"][0]["status"] == "created_and_activated"


def test_hospital_result_to_dict_excludes_error_when_none(app):
    with app.app_context():
        batch = Batch(
            batch_id="test-uuid-err-none",
            total_hospitals=1,
            processed_hospitals=1,
            failed_hospitals=0,
            processing_time_seconds=0.5,
            batch_activated=True,
            status="completed",
        )
        db.session.add(batch)
        db.session.flush()

        result_row = HospitalResult(
            batch_id="test-uuid-err-none",
            row_number=1,
            hospital_id=10,
            name="No Error Hospital",
            status="created_and_activated",
            error=None,
        )
        db.session.add(result_row)
        db.session.commit()

        result = result_row.to_dict()

    assert "error" not in result


def test_hospital_result_to_dict_includes_error_when_set(app):
    with app.app_context():
        batch = Batch(
            batch_id="test-uuid-err-set",
            total_hospitals=1,
            processed_hospitals=0,
            failed_hospitals=1,
            processing_time_seconds=0.5,
            batch_activated=False,
            status="failed",
        )
        db.session.add(batch)
        db.session.flush()

        result_row = HospitalResult(
            batch_id="test-uuid-err-set",
            row_number=1,
            hospital_id=None,
            name="Failed Hospital",
            status="failed",
            error="Connection refused",
        )
        db.session.add(result_row)
        db.session.commit()

        result = result_row.to_dict()

    assert "error" in result
    assert result["error"] == "Connection refused"
    assert result["hospital_id"] is None


def test_hospital_result_to_dict_row_field_uses_row_number(app):
    with app.app_context():
        batch = Batch(
            batch_id="test-uuid-row",
            total_hospitals=1,
            processed_hospitals=1,
            failed_hospitals=0,
            processing_time_seconds=0.1,
            batch_activated=True,
            status="completed",
        )
        db.session.add(batch)
        db.session.flush()

        result_row = HospitalResult(
            batch_id="test-uuid-row",
            row_number=7,
            hospital_id=99,
            name="Row Test Hospital",
            status="created_and_activated",
            error=None,
        )
        db.session.add(result_row)
        db.session.commit()

        result = result_row.to_dict()

    assert result["row"] == 7
