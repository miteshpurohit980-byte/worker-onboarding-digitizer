"""SQLite via SQLAlchemy. Corrections never store personal values."""
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, Date, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import declarative_base, sessionmaker
from .config import DB_URL

Base = declarative_base()


class Worker(Base):
    __tablename__ = "workers"
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    consent = Column(Boolean, default=False)


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    worker_id = Column(Integer, ForeignKey("workers.id"))
    type = Column(String)
    path = Column(Text)


class FieldValue(Base):
    __tablename__ = "field_values"
    id = Column(Integer, primary_key=True)
    worker_id = Column(Integer, ForeignKey("workers.id"))
    field = Column(String)
    value = Column(Text)
    source = Column(String)
    status = Column(String)
    confidence = Column(Float)


class Correction(Base):
    __tablename__ = "corrections"
    id = Column(Integer, primary_key=True)
    field = Column(String)
    source = Column(String)      # which source/engine produced the auto value
    confidence = Column(Float)
    was_changed = Column(Boolean)
    timestamp = Column(DateTime, default=datetime.utcnow)


class Attendance(Base):
    """One row per worker per day. day_type is NULL until someone overrides the default (Sunday = Holiday).
    Times are naive India time (see core/attendance.py)."""
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("worker_id", "day"),)   # a double tap can never make two rows
    id = Column(Integer, primary_key=True)
    worker_id = Column(Integer, ForeignKey("workers.id"), index=True)
    day = Column(Date)
    day_type = Column(String, nullable=True)
    in_time = Column(DateTime, nullable=True)
    out_time = Column(DateTime, nullable=True)


class PaySetting(Base):
    __tablename__ = "pay_settings"
    worker_id = Column(Integer, ForeignKey("workers.id"), primary_key=True)
    hours_per_day = Column(Float, default=8.0)
    ot_multiplier = Column(Float, default=1.0)


_engine = None
_Session = None


def session():
    global _engine, _Session
    if _engine is None:
        _engine = create_engine(DB_URL)
        Base.metadata.create_all(_engine)
        _Session = sessionmaker(bind=_engine)
    return _Session()
