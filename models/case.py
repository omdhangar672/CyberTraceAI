from datetime import datetime, timezone
import secrets

from models import db

class Case(db.Model):

    __tablename__ = "cases"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    case_ref = db.Column(
        db.String(20),
        unique=True,
        nullable=False,
        default=lambda: "CT-" + secrets.token_hex(4).upper()
    )

    title = db.Column(
        db.String(150),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=False
    )

    severity = db.Column(
        db.String(20),
        nullable=False,
        default="Medium"
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="Open"
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    def __repr__(self):

        return f"Case('{self.case_ref}', '{self.title}')"