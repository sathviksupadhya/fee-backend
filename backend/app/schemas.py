from datetime import date
from typing import Optional

from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class BatchCreate(BaseModel):
    name: str
    annual_fee: float
    due_date: Optional[date] = None


class BatchUpdate(BaseModel):
    name: str
    annual_fee: float
    due_date: Optional[date] = None
    active: bool = True


class StudentCreate(BaseModel):
    name: str
    parent_name: Optional[str] = None
    phone: str
    batch_id: int
    joined_date: Optional[date] = None
    notes: Optional[str] = None


class StudentUpdate(BaseModel):
    name: str
    parent_name: Optional[str] = None
    phone: str
    batch_id: int
    joined_date: Optional[date] = None
    notes: Optional[str] = None
    active: bool = True


class PaymentCreate(BaseModel):
    student_id: int
    amount: float
    paid_on: date
    note: Optional[str] = None