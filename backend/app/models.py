from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Date,
    DateTime,
    ForeignKey,
    Boolean,
)
from sqlalchemy.orm import relationship
from datetime import datetime

from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    session_token = Column(String, nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Batch(Base):
    __tablename__ = "batches"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)

    annual_fee = Column(Float, nullable=False, default=0)

    due_date = Column(Date, nullable=True)

    active = Column(Boolean, default=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    students = relationship(
        "Student",
        back_populates="batch",
    )


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String, nullable=False)

    parent_name = Column(String, nullable=True)

    phone = Column(String, nullable=False)

    batch_id = Column(
        Integer,
        ForeignKey("batches.id"),
        nullable=False,
    )

    joined_date = Column(Date, nullable=True)

    notes = Column(String, nullable=True)

    active = Column(Boolean, default=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    batch = relationship(
        "Batch",
        back_populates="students",
    )

    payments = relationship(
        "Payment",
        back_populates="student",
        cascade="all, delete-orphan",
    )


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False,
    )

    amount = Column(Float, nullable=False)

    paid_on = Column(Date, nullable=False)

    note = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    student = relationship(
        "Student",
        back_populates="payments",
    )