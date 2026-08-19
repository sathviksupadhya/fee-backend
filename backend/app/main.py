import os

from datetime import date
from typing import Optional
import os
from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Header,
)
from fastapi.middleware.cors import CORSMiddleware
from .schemas import (
    LoginRequest,
    ChangePasswordRequest,
    BatchCreate,
    BatchUpdate,
    StudentCreate,
    StudentUpdate,
    PaymentCreate,
)
from pydantic import BaseModel

from sqlalchemy.orm import Session
from sqlalchemy import func

from .database import (
    Base,
    engine,
    SessionLocal,
    get_db,
)

from .models import (
    User,
    Batch,
    Student,
    Payment,
)

from .security import (
    hash_password,
    verify_password,
    generate_token,
)


Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="DanceLedger API",
    version="1.0.0",
)

from fastapi.middleware.cors import CORSMiddleware

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://fee-frontend-nine.vercel.app",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
    ],
)


# ============================================================
# DEFAULT ADMIN
# ============================================================


def create_default_admin():
    db = SessionLocal()

    try:
        existing_user = db.query(User).first()

        if existing_user:
            return

        username = os.getenv(
            "DANCE_LEDGER_ADMIN",
            "admin",
        )

        password = os.getenv(
            "DANCE_LEDGER_PASSWORD",
            "dance123",
        )

        user = User(
            username=username,
            password_hash=hash_password(password),
        )

        db.add(user)
        db.commit()

        print("------------------------------------------------")
        print("DanceLedger default login")
        print(f"Username: {username}")
        print(f"Password: {password}")
        print("CHANGE THE PASSWORD AFTER LOGIN.")
        print("------------------------------------------------")

    finally:
        db.close()


create_default_admin()


# ============================================================
# AUTHENTICATION
# ============================================================


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
        )

    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication header",
        )

    token = authorization.replace(
        "Bearer ",
        "",
        1,
    ).strip()

    user = (
        db.query(User)
        .filter(User.session_token == token)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session",
        )

    return user


@app.post("/api/auth/login")
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    user = (
        db.query(User)
        .filter(User.username == request.username)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )

    if not verify_password(
        request.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )

    token = generate_token()

    user.session_token = token

    db.commit()

    return {
        "token": token,
        "username": user.username,
    }


@app.post("/api/auth/logout")
def logout(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.session_token = None

    db.commit()

    return {
        "message": "Logged out successfully"
    }


@app.get("/api/auth/me")
def auth_me(
    user: User = Depends(get_current_user),
):
    return {
        "id": user.id,
        "username": user.username,
    }


@app.post("/api/auth/change-password")
def change_password(
    request: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(
        request.current_password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect",
        )

    if len(request.new_password) < 6:
        raise HTTPException(
            status_code=400,
            detail="New password must contain at least 6 characters",
        )

    user.password_hash = hash_password(
        request.new_password
    )

    db.commit()

    return {
        "message": "Password changed successfully"
    }


# ============================================================
# HELPERS
# ============================================================


def get_student_payment_total(
    db: Session,
    student_id: int,
):
    total = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.student_id == student_id)
        .scalar()
    )

    return float(total or 0)


def calculate_status(
    annual_fee: float,
    paid: float,
    due_date: Optional[date],
):
    balance = max(annual_fee - paid, 0)

    if balance <= 0:
        return "paid"

    if due_date and date.today() > due_date:
        return "overdue"

    if paid > 0:
        return "partial"

    return "unpaid"


def student_payment_response(
    student: Student,
    db: Session,
):
    paid = get_student_payment_total(
        db,
        student.id,
    )

    annual_fee = float(
        student.batch.annual_fee or 0
    )

    balance = max(
        annual_fee - paid,
        0,
    )

    status = calculate_status(
        annual_fee,
        paid,
        student.batch.due_date,
    )

    return {
        "id": student.id,
        "name": student.name,
        "parent_name": student.parent_name,
        "phone": student.phone,
        "batch_id": student.batch_id,
        "batch_name": student.batch.name,
        "annual_fee": annual_fee,
        "paid": paid,
        "balance": balance,
        "status": status,
        "due_date": student.batch.due_date,
        "active": student.active,
    }


# ============================================================
# DASHBOARD
# ============================================================


@app.get("/api/dashboard")
def dashboard(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    students = (
        db.query(Student)
        .filter(Student.active == True)
        .all()
    )

    total_fee = 0
    total_collected = 0
    total_balance = 0

    paid_count = 0
    partial_count = 0
    unpaid_count = 0
    overdue_count = 0

    outstanding_students = []

    for student in students:
        summary = student_payment_response(
            student,
            db,
        )

        total_fee += summary["annual_fee"]
        total_collected += summary["paid"]
        total_balance += summary["balance"]

        if summary["status"] == "paid":
            paid_count += 1

        elif summary["status"] == "partial":
            partial_count += 1

        elif summary["status"] == "unpaid":
            unpaid_count += 1

        elif summary["status"] == "overdue":
            overdue_count += 1

        if summary["balance"] > 0:
            outstanding_students.append(summary)

    return {
        "total_students": len(students),
        "total_fee": total_fee,
        "total_collected": total_collected,
        "total_balance": total_balance,
        "paid_count": paid_count,
        "partial_count": partial_count,
        "unpaid_count": unpaid_count,
        "overdue_count": overdue_count,
        "outstanding_students": outstanding_students[:10],
    }


# ============================================================
# BATCH SETTINGS
# ============================================================


@app.get("/api/batches")
def list_batches(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batches = (
        db.query(Batch)
        .order_by(Batch.name.asc())
        .all()
    )

    return [
        {
            "id": batch.id,
            "name": batch.name,
            "annual_fee": batch.annual_fee,
            "due_date": batch.due_date,
            "active": batch.active,
        }
        for batch in batches
    ]


@app.post("/api/batches")
def create_batch(
    request: BatchCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if request.annual_fee < 0:
        raise HTTPException(
            status_code=400,
            detail="Annual fee cannot be negative",
        )

    existing = (
        db.query(Batch)
        .filter(func.lower(Batch.name) == request.name.lower())
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Batch already exists",
        )

    batch = Batch(
        name=request.name.strip(),
        annual_fee=request.annual_fee,
        due_date=request.due_date,
    )

    db.add(batch)
    db.commit()
    db.refresh(batch)

    return {
        "id": batch.id,
        "message": "Batch created successfully",
    }


@app.put("/api/batches/{batch_id}")
def update_batch(
    batch_id: int,
    request: BatchUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = (
        db.query(Batch)
        .filter(Batch.id == batch_id)
        .first()
    )

    if not batch:
        raise HTTPException(
            status_code=404,
            detail="Batch not found",
        )

    batch.name = request.name.strip()
    batch.annual_fee = request.annual_fee
    batch.due_date = request.due_date
    batch.active = request.active

    db.commit()

    return {
        "message": "Batch updated successfully"
    }


@app.delete("/api/batches/{batch_id}")
def delete_batch(
    batch_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = (
        db.query(Batch)
        .filter(Batch.id == batch_id)
        .first()
    )

    if not batch:
        raise HTTPException(
            status_code=404,
            detail="Batch not found",
        )

    student_count = (
        db.query(Student)
        .filter(Student.batch_id == batch_id)
        .count()
    )

    if student_count > 0:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete a batch that has students",
        )

    db.delete(batch)
    db.commit()

    return {
        "message": "Batch deleted successfully"
    }


# ============================================================
# STUDENTS
# ============================================================


@app.get("/api/students")
def list_students(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    students = (
        db.query(Student)
        .order_by(Student.name.asc())
        .all()
    )

    return [
        {
            "id": student.id,
            "name": student.name,
            "parent_name": student.parent_name,
            "phone": student.phone,
            "batch_id": student.batch_id,
            "batch_name": student.batch.name,
            "joined_date": student.joined_date,
            "notes": student.notes,
            "active": student.active,
        }
        for student in students
    ]


@app.post("/api/students")
def create_student(
    request: StudentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = (
        db.query(Batch)
        .filter(Batch.id == request.batch_id)
        .first()
    )

    if not batch:
        raise HTTPException(
            status_code=400,
            detail="Selected batch does not exist",
        )

    student = Student(
        name=request.name.strip(),
        parent_name=(
            request.parent_name.strip()
            if request.parent_name
            else None
        ),
        phone=request.phone.strip(),
        batch_id=request.batch_id,
        joined_date=request.joined_date,
        notes=request.notes,
    )

    db.add(student)
    db.commit()
    db.refresh(student)

    return {
        "id": student.id,
        "message": "Student added successfully",
    }


@app.put("/api/students/{student_id}")
def update_student(
    student_id: int,
    request: StudentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = (
        db.query(Student)
        .filter(Student.id == student_id)
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found",
        )

    batch = (
        db.query(Batch)
        .filter(Batch.id == request.batch_id)
        .first()
    )

    if not batch:
        raise HTTPException(
            status_code=400,
            detail="Selected batch does not exist",
        )

    student.name = request.name.strip()
    student.parent_name = request.parent_name
    student.phone = request.phone.strip()
    student.batch_id = request.batch_id
    student.joined_date = request.joined_date
    student.notes = request.notes
    student.active = request.active

    db.commit()

    return {
        "message": "Student updated successfully"
    }


@app.delete("/api/students/{student_id}")
def delete_student(
    student_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = (
        db.query(Student)
        .filter(Student.id == student_id)
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found",
        )

    db.delete(student)
    db.commit()

    return {
        "message": "Student deleted successfully"
    }


# ============================================================
# PAYMENTS
# ============================================================


@app.get("/api/payment-summary")
def payment_summary(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    students = (
        db.query(Student)
        .filter(Student.active == True)
        .order_by(Student.name.asc())
        .all()
    )

    return [
        student_payment_response(
            student,
            db,
        )
        for student in students
    ]


@app.post("/api/payments")
def add_payment(
    request: PaymentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if request.amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="Payment amount must be greater than zero",
        )

    student = (
        db.query(Student)
        .filter(Student.id == request.student_id)
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found",
        )

    already_paid = get_student_payment_total(
        db,
        student.id,
    )

    annual_fee = float(
        student.batch.annual_fee
    )

    balance = max(
        annual_fee - already_paid,
        0,
    )

    if balance <= 0:
        raise HTTPException(
            status_code=400,
            detail="Student has already paid the full fee",
        )

    if request.amount > balance:
        raise HTTPException(
            status_code=400,
            detail=f"Payment cannot exceed remaining balance of {balance}",
        )

    payment = Payment(
        student_id=request.student_id,
        amount=request.amount,
        paid_on=request.paid_on,
        note=request.note,
    )

    db.add(payment)
    db.commit()
    db.refresh(payment)

    return {
        "id": payment.id,
        "message": "Payment recorded successfully",
    }


@app.get("/api/students/{student_id}/payments")
def student_payments(
    student_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = (
        db.query(Student)
        .filter(Student.id == student_id)
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found",
        )

    payments = (
        db.query(Payment)
        .filter(Payment.student_id == student_id)
        .order_by(Payment.paid_on.desc())
        .all()
    )

    return [
        {
            "id": payment.id,
            "amount": payment.amount,
            "paid_on": payment.paid_on,
            "note": payment.note,
        }
        for payment in payments
    ]


@app.delete("/api/payments/{payment_id}")
def delete_payment(
    payment_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id)
        .first()
    )

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Payment not found",
        )

    db.delete(payment)
    db.commit()

    return {
        "message": "Payment deleted successfully"
    }


# ============================================================
# HEALTH
# ============================================================


@app.get("/")
def root():
    return {
        "name": "DanceLedger API",
        "status": "running",
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
    }