from datetime import date

from app.database import SessionLocal
from app.models import Batch, Student, Payment


db = SessionLocal()

try:
    # Avoid duplicate seed data
    if db.query(Student).count() > 0:
        print("Seed skipped: students already exist.")
        raise SystemExit

    beginners = Batch(
        name="Beginners",
        annual_fee=12000,
        due_date=date(2027, 3, 31),
    )

    intermediate = Batch(
        name="Intermediate",
        annual_fee=15000,
        due_date=date(2027, 3, 31),
    )

    db.add_all([
        beginners,
        intermediate,
    ])

    db.commit()

    db.refresh(beginners)
    db.refresh(intermediate)

    students = [
        Student(
            name="Ananya",
            parent_name="Ramesh",
            phone="919876543210",
            batch_id=beginners.id,
            joined_date=date(2026, 6, 1),
        ),
        Student(
            name="Rahul",
            parent_name="Suresh",
            phone="919876543211",
            batch_id=beginners.id,
            joined_date=date(2026, 6, 5),
        ),
        Student(
            name="Meera",
            parent_name="Lakshmi",
            phone="919876543212",
            batch_id=intermediate.id,
            joined_date=date(2026, 6, 10),
        ),
    ]

    db.add_all(students)
    db.commit()

    for student in students:
        db.refresh(student)

    # Example partial payment
    payment = Payment(
        student_id=students[0].id,
        amount=5000,
        paid_on=date.today(),
        note="UPI",
    )

    db.add(payment)
    db.commit()

    print("Seed completed successfully.")

finally:
    db.close()