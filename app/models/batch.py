from datetime import datetime, timezone

from app.extensions import db


class Batch(db.Model):
    __tablename__ = "batches"

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.String(36), unique=True, nullable=False, index=True)
    total_hospitals = db.Column(db.Integer, nullable=False)
    processed_hospitals = db.Column(db.Integer, nullable=False, default=0)
    failed_hospitals = db.Column(db.Integer, nullable=False, default=0)
    processing_time_seconds = db.Column(db.Float, nullable=False, default=0.0)
    batch_activated = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(50), nullable=False, default="pending")
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    results = db.relationship(
        "HospitalResult",
        backref="batch",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="HospitalResult.row_number",
    )

    def to_dict(self):
        return {
            "batch_id": self.batch_id,
            "total_hospitals": self.total_hospitals,
            "processed_hospitals": self.processed_hospitals,
            "failed_hospitals": self.failed_hospitals,
            "processing_time_seconds": self.processing_time_seconds,
            "batch_activated": self.batch_activated,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "hospitals": [r.to_dict() for r in self.results],
        }


class HospitalResult(db.Model):
    __tablename__ = "hospital_results"

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(
        db.String(36), db.ForeignKey("batches.batch_id"), nullable=False
    )
    row_number = db.Column(db.Integer, nullable=False)
    hospital_id = db.Column(db.Integer, nullable=True)
    name = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(50), nullable=False)
    error = db.Column(db.Text, nullable=True)

    def to_dict(self):
        result = {
            "row": self.row_number,
            "hospital_id": self.hospital_id,
            "name": self.name,
            "status": self.status,
        }
        if self.error:
            result["error"] = self.error
        return result
