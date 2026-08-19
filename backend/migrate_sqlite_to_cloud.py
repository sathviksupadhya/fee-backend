import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import (
    Base,
    User,
    Batch,
    Student,
    Payment,
)


# --------------------------------------------------
# CONFIG
# --------------------------------------------------

load_dotenv()

CLOUD_URL = os.getenv("DATABASE_URL")
SQLITE_URL = "sqlite:///./dance_fees.db"


if not CLOUD_URL:
    raise RuntimeError(
        "DATABASE_URL is missing from .env"
    )


if not os.path.exists("dance_fees.db"):
    raise RuntimeError(
        "dance_fees.db was not found. "
        "Run this script from the backend folder."
    )


# --------------------------------------------------
# DATABASE CONNECTIONS
# --------------------------------------------------

sqlite_engine = create_engine(
    SQLITE_URL,
    connect_args={
        "check_same_thread": False
    },
)


cloud_engine = create_engine(
    CLOUD_URL,
    pool_pre_ping=True,
)


SQLiteSession = sessionmaker(
    bind=sqlite_engine
)

CloudSession = sessionmaker(
    bind=cloud_engine
)


# Create missing tables in cloud
Base.metadata.create_all(
    bind=cloud_engine
)


source = SQLiteSession()
target = CloudSession()


batch_map = {}
student_map = {}


# --------------------------------------------------
# MIGRATION
# --------------------------------------------------

try:
    print("")
    print("======================================")
    print(" SQLite -> Cloud migration")
    print("======================================")
    print("")

    # ----------------------------------------------
    # CHECK SOURCE
    # ----------------------------------------------

    source_users = source.query(User).count()
    source_batches = source.query(Batch).count()
    source_students = source.query(Student).count()
    source_payments = source.query(Payment).count()

    print("SQLite database contains:")
    print(f"Users:    {source_users}")
    print(f"Batches:  {source_batches}")
    print(f"Students: {source_students}")
    print(f"Payments: {source_payments}")
    print("")


    # ----------------------------------------------
    # SAFETY CHECK
    # ----------------------------------------------

    cloud_students = target.query(
        Student
    ).count()

    cloud_payments = target.query(
        Payment
    ).count()


    if cloud_students > 0 or cloud_payments > 0:
        raise RuntimeError(
            "\nCloud database already contains "
            "student/payment data.\n"
            "Migration stopped to prevent duplicates."
        )


    # ----------------------------------------------
    # USERS
    # ----------------------------------------------

    print("Migrating users...")


    for old_user in source.query(User).all():

        existing_user = (
            target.query(User)
            .filter(
                User.username ==
                old_user.username
            )
            .first()
        )


        if existing_user:

            print(
                f"User '{old_user.username}' "
                "already exists - updating."
            )

            existing_user.password_hash = (
                old_user.password_hash
            )

            existing_user.session_token = None

        else:

            new_user = User(
                username=old_user.username,
                password_hash=(
                    old_user.password_hash
                ),
                session_token=None,
            )

            target.add(new_user)


    target.commit()

    print("Users migrated.")
    print("")


    # ----------------------------------------------
    # BATCHES
    # ----------------------------------------------

    print("Migrating batches...")


    for old_batch in (
        source.query(Batch)
        .order_by(Batch.id)
        .all()
    ):

        existing_batch = (
            target.query(Batch)
            .filter(
                Batch.name ==
                old_batch.name
            )
            .first()
        )


        if existing_batch:

            print(
                f"Batch '{old_batch.name}' "
                "already exists - updating."
            )

            existing_batch.annual_fee = (
                old_batch.annual_fee
            )

            existing_batch.due_date = (
                old_batch.due_date
            )

            existing_batch.active = (
                old_batch.active
            )

            target.flush()

            batch_map[
                old_batch.id
            ] = existing_batch.id

        else:

            new_batch = Batch(
                name=old_batch.name,
                annual_fee=(
                    old_batch.annual_fee
                ),
                due_date=(
                    old_batch.due_date
                ),
                active=(
                    old_batch.active
                ),
            )

            target.add(new_batch)

            target.flush()

            batch_map[
                old_batch.id
            ] = new_batch.id


    target.commit()

    print(
        f"Batches migrated: "
        f"{len(batch_map)}"
    )

    print("")


    # ----------------------------------------------
    # STUDENTS
    # ----------------------------------------------

    print("Migrating students...")


    for old_student in (
        source.query(Student)
        .order_by(Student.id)
        .all()
    ):

        new_batch_id = batch_map.get(
            old_student.batch_id
        )


        if not new_batch_id:
            raise RuntimeError(
                f"Could not find batch mapping "
                f"for student "
                f"'{old_student.name}'."
            )


        new_student = Student(
            name=old_student.name,

            parent_name=(
                old_student.parent_name
            ),

            phone=old_student.phone,

            batch_id=new_batch_id,

            joined_date=(
                old_student.joined_date
            ),

            notes=old_student.notes,

            active=old_student.active,
        )


        target.add(new_student)

        target.flush()


        student_map[
            old_student.id
        ] = new_student.id


    target.commit()


    print(
        f"Students migrated: "
        f"{len(student_map)}"
    )

    print("")


    # ----------------------------------------------
    # PAYMENTS
    # ----------------------------------------------

    print("Migrating payments...")


    payment_count = 0


    for old_payment in (
        source.query(Payment)
        .order_by(Payment.id)
        .all()
    ):

        new_student_id = (
            student_map.get(
                old_payment.student_id
            )
        )


        if not new_student_id:
            raise RuntimeError(
                "Could not find student mapping "
                f"for payment "
                f"{old_payment.id}."
            )


        new_payment = Payment(
            student_id=new_student_id,

            amount=old_payment.amount,

            paid_on=old_payment.paid_on,

            note=old_payment.note,
        )


        target.add(new_payment)

        payment_count += 1


    target.commit()


    print(
        f"Payments migrated: "
        f"{payment_count}"
    )

    print("")


    # ----------------------------------------------
    # VERIFY CLOUD DATABASE
    # ----------------------------------------------

    cloud_users = target.query(
        User
    ).count()

    cloud_batches = target.query(
        Batch
    ).count()

    cloud_students = target.query(
        Student
    ).count()

    cloud_payments = target.query(
        Payment
    ).count()


    print("======================================")
    print(" MIGRATION COMPLETED SUCCESSFULLY")
    print("======================================")
    print("")

    print("Cloud database now contains:")
    print(f"Users:    {cloud_users}")
    print(f"Batches:  {cloud_batches}")
    print(f"Students: {cloud_students}")
    print(f"Payments: {cloud_payments}")
    print("")

    print(
        "Your application is now using "
        "the cloud PostgreSQL database."
    )

    print("")


except Exception as error:

    target.rollback()

    print("")
    print("======================================")
    print(" MIGRATION FAILED")
    print("======================================")
    print("")

    print(error)

    print("")

    raise


finally:

    source.close()
    target.close()