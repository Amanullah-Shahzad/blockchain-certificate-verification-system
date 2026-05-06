#!/usr/bin/python3
"""
Academic platform routes for admin, student, and public verifier flows.
"""
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import qrcode
from flask import abort, jsonify, request, send_from_directory
from werkzeug.utils import secure_filename

from app.Authorization.authenticate import require_roles
from app.api.v1.views import app_views
from app.api.v1.views.certificate_contract import (
    get_certificate_on_chain,
    normalize_certificate_hash,
    register_certificate_on_chain,
)
from app.models import storage
from app.models.certificate import Certificate
from app.models.certificate_request_verification import VerifyCertificate
from app.models.user import User

BACKEND_DIR = Path(__file__).resolve().parents[4]
UPLOAD_ROOT = BACKEND_DIR / "uploads"
FRONTEND_URL = os.environ.get("BCV_FRONTEND_URL", "http://localhost:3000")


def ensure_upload_dir(*parts):
    """
    Create an upload directory if it does not exist.
    """
    directory = UPLOAD_ROOT.joinpath(*parts)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def split_full_name(full_name):
    """
    Split a full name into first and last name fields.
    """
    name_parts = full_name.strip().split()
    first_name = name_parts[0] if name_parts else ""
    last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""
    return first_name, last_name


def get_latest_certificate(student_id):
    """
    Return the latest certificate for a student.
    """
    certificates = [
        certificate for certificate in storage.all(Certificate).values()
        if certificate.user_id == student_id
    ]
    if not certificates:
        return None
    certificates.sort(key=lambda item: item.created_at or datetime.min, reverse=True)
    return certificates[0]


def build_file_url(relative_path):
    """
    Convert a stored relative upload path to a public API URL.
    """
    if not relative_path:
        return None
    return f"{request.host_url.rstrip('/')}/api/v1/files/{relative_path}"


def serialize_certificate(certificate):
    """
    Normalize certificate payloads for the frontend.
    """
    if not certificate:
        return None

    data = certificate.to_dict()
    data["certificate_pdf_url"] = build_file_url(certificate.certificate_pdf_path)
    data["student_photo_url"] = build_file_url(certificate.student_photo_path)
    data["qr_code_url"] = build_file_url(certificate.qr_code_path)
    return data


def serialize_student(student):
    """
    Normalize student payloads for admin and student dashboards.
    """
    latest_certificate = get_latest_certificate(student.id)
    certificate_data = serialize_certificate(latest_certificate)
    full_name = " ".join(
        part for part in [student.first_name, student.last_name] if part
    ).strip()

    return {
        "id": student.id,
        "full_name": full_name,
        "first_name": student.first_name,
        "last_name": student.last_name,
        "email": student.email,
        "phone_number": student.phone_number,
        "registration_number": student.registration_number,
        "university_name": student.university_name,
        "department": student.department,
        "program_degree": student.program_degree,
        "role": student.role,
        "certificate": certificate_data,
        "certificate_status": (
            certificate_data["certificate_status"]
            if certificate_data else "not_issued"
        ),
    }


def get_student(student_id):
    """
    Fetch a student record or return 404.
    """
    student = storage.get(User, student_id)
    if not student or student.role not in ("student", "user"):
        abort(404, description="Student not found")
    return student


def save_uploaded_file(file_storage, category, filename_prefix):
    """
    Persist an uploaded file and return its relative path.
    """
    if not file_storage or not file_storage.filename:
        return None

    extension = Path(secure_filename(file_storage.filename)).suffix.lower()
    filename = f"{filename_prefix}-{uuid4().hex}{extension}"
    destination_dir = ensure_upload_dir(category)
    destination_path = destination_dir / filename
    file_storage.save(destination_path)
    return f"{category}/{filename}"


def generate_qr_code(certificate_hash):
    """
    Generate a QR code image that points to the public verifier.
    """
    verify_url = f"{FRONTEND_URL.rstrip('/')}/verifier?hash={certificate_hash}"
    qr_directory = ensure_upload_dir("qr")
    qr_filename = f"{certificate_hash}.png"
    qr_path = qr_directory / qr_filename
    image = qrcode.make(verify_url)
    image.save(qr_path)
    return f"qr/{qr_filename}"


def upsert_verification_status(certificate):
    """
    Keep the legacy verification table in sync with the new certificate status.
    """
    verification = storage.get_certificates_status(VerifyCertificate, certificate.id)
    if verification:
        verification.certificate_status = certificate.certificate_status
    else:
        verification = VerifyCertificate(
            user_id=certificate.user_id,
            school_id=certificate.school_id,
            certificate_id=certificate.id,
            certificate_status=certificate.certificate_status,
        )
        verification.save()
    return verification


@app_views.route('/files/<path:relative_path>', methods=['GET'], strict_slashes=False)
def get_uploaded_file(relative_path):
    """
    Serve generated/uploaded files through the API.
    """
    file_path = (UPLOAD_ROOT / relative_path).resolve()
    if not str(file_path).startswith(str(UPLOAD_ROOT.resolve())) or not file_path.exists():
        abort(404)
    return send_from_directory(file_path.parent, file_path.name, as_attachment=False)


@app_views.route('/admin/students', methods=['GET'], strict_slashes=False)
@require_roles('admin')
def get_students_for_admin():
    """
    Return all student accounts for the admin dashboard.
    """
    students = [
        serialize_student(student)
        for student in storage.all(User).values()
        if student.role == "student"
    ]
    students.sort(key=lambda item: item["full_name"].lower())
    return jsonify(students)


@app_views.route('/admin/students', methods=['POST'], strict_slashes=False)
@require_roles('admin')
def create_student_account():
    """
    Create a student account from the admin dashboard.
    """
    data = request.get_json()
    if not data:
        abort(400, description="Not a JSON")

    required_fields = [
        "full_name",
        "registration_number",
        "email",
        "university_name",
        "department",
        "program_degree",
        "password",
    ]
    for field in required_fields:
        if not data.get(field):
            abort(400, description=f"Missing {field}")

    if storage.get_email(User, data["email"]):
        abort(400, description="Student email already exists")

    first_name, last_name = split_full_name(data["full_name"])
    student = User(
        email=data["email"],
        password=data["password"],
        first_name=first_name,
        last_name=last_name,
        registration_number=data["registration_number"],
        university_name=data["university_name"],
        department=data["department"],
        program_degree=data["program_degree"],
        phone_number=data.get("phone_number"),
        role="student",
    )
    student.save()
    return jsonify(serialize_student(student)), 201


@app_views.route(
    '/admin/students/<student_id>/issue-certificate',
    methods=['POST'],
    strict_slashes=False,
)
@require_roles('admin')
def issue_student_certificate(student_id):
    """
    Issue a certificate, register it on chain, and generate a QR code.
    """
    try:
        student = get_student(student_id)
        account = request.form.get("account")
        percentage = request.form.get("percentage")
        grade = request.form.get("grade")
        issue_date = request.form.get("issue_date")
        certificate_pdf = request.files.get("certificate_pdf")
        student_photo = request.files.get("student_photo")

        if not account:
            abort(400, description="Missing account")
        if not percentage:
            abort(400, description="Missing percentage")
        if not grade:
            abort(400, description="Missing grade")
        if not certificate_pdf:
            abort(400, description="Missing certificate PDF")
        if not student_photo:
            abort(400, description="Missing student photo")

        if not student.university_name:
            abort(400, description="Student is missing university name")
        if not student.department:
            abort(400, description="Student is missing department")
        if not student.program_degree:
            abort(400, description="Student is missing program / degree")

        certificate = get_latest_certificate(student.id)
        if not certificate:
            certificate = Certificate(
                student_name=" ".join(
                    part for part in [student.first_name, student.last_name] if part
                ).strip(),
                student_email=student.email,
                school_name=student.university_name,
                school_major=student.program_degree,
                school_department=student.department,
                school_location="",
                user_id=student.id,
                certificate_status="issued",
            )

        certificate.student_name = " ".join(
            part for part in [student.first_name, student.last_name] if part
        ).strip()
        certificate.student_email = student.email
        certificate.school_name = student.university_name
        certificate.school_major = student.program_degree
        certificate.school_department = student.department
        certificate.grade = grade
        certificate.percentage = percentage
        certificate.completion_data = (
            datetime.strptime(issue_date, "%Y-%m-%d") if issue_date else datetime.utcnow()
        )
        certificate.certificate_pdf_path = save_uploaded_file(
            certificate_pdf, "certificates", student.id
        )
        certificate.student_photo_path = save_uploaded_file(
            student_photo, "photos", student.id
        )
        certificate.save()

        blockchain_data = register_certificate_on_chain(
            certificate,
            account,
            verify_on_chain=True,
        )

        certificate.certificate_hash = blockchain_data["certificate_hash"]
        certificate.transaction_hash = blockchain_data["transaction_hash"]
        certificate.qr_code_path = generate_qr_code(certificate.certificate_hash)
        certificate.certificate_status = (
            "verified" if blockchain_data["verified"] else "issued"
        )
        certificate.verified_certificate = blockchain_data["verified"]
        certificate.save()
        upsert_verification_status(certificate)

        return jsonify({
            "student": serialize_student(student),
            "certificate": serialize_certificate(certificate),
        })
    except ValueError as error:
        abort(400, description=str(error))
    except FileNotFoundError as error:
        abort(503, description=str(error))
    except Exception as error:
        abort(500, description=str(error))


@app_views.route('/students/me/dashboard', methods=['GET'], strict_slashes=False)
@require_roles('student', 'user')
def get_student_dashboard():
    """
    Return only the authenticated student's dashboard data.
    """
    student_id = request.token_payload.get('user_id')
    student = get_student(student_id)
    return jsonify(serialize_student(student))


@app_views.route('/public/verify/<certificate_hash>', methods=['GET'], strict_slashes=False)
def verify_public_certificate(certificate_hash):
    """
    Verify a certificate hash against the database and blockchain.
    """
    try:
        normalized_hash = normalize_certificate_hash(certificate_hash)
    except ValueError as error:
        return jsonify({
            "status": "invalid",
            "message": str(error),
        }), 400

    certificate = next(
        (
            item for item in storage.all(Certificate).values()
            if item.certificate_hash == normalized_hash
        ),
        None,
    )
    if not certificate:
        return jsonify({
            "status": "not_found",
            "message": "Certificate not found",
        }), 404

    try:
        on_chain = get_certificate_on_chain(normalized_hash)
    except FileNotFoundError:
        return jsonify({
            "status": "service_unavailable",
            "message": (
                "Contract artifact is missing. Run Hardhat compile before "
                "verifying certificates."
            ),
        }), 503
    except ConnectionError:
        return jsonify({
            "status": "service_unavailable",
            "message": "Blockchain RPC is not reachable.",
        }), 503
    except Exception as error:
        return jsonify({
            "status": "service_unavailable",
            "message": str(error),
        }), 503

    if not on_chain["student_name"]:
        return jsonify({
            "status": "not_found",
            "message": "Certificate not found on blockchain",
        }), 404

    if not on_chain["verified"]:
        return jsonify({
            "status": "invalid",
            "message": "Certificate hash exists but is not verified",
        }), 200

    return jsonify({
        "status": "valid",
        "certificate": {
            "student_name": certificate.student_name,
            "university": certificate.school_name,
            "department": certificate.school_department,
            "program_degree": certificate.school_major,
            "issue_date": (
                certificate.completion_data.strftime("%Y-%m-%d")
                if certificate.completion_data else None
            ),
            "certificate_hash": certificate.certificate_hash,
            "transaction_hash": certificate.transaction_hash,
            "grade": certificate.grade,
            "percentage": certificate.percentage,
            "certificate_pdf_url": build_file_url(certificate.certificate_pdf_path),
            "student_photo_url": build_file_url(certificate.student_photo_path),
            "qr_code_url": build_file_url(certificate.qr_code_path),
        }
    })
