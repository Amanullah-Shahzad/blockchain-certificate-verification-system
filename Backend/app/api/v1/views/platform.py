#!/usr/bin/python3
"""
Academic platform routes for admin, student, and public verifier flows.
"""
import json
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
from app.models.transcript_semester import TranscriptSemester
from app.models.transcript_subject import TranscriptSubject
from app.models.user import User

BACKEND_DIR = Path(__file__).resolve().parents[4]
UPLOAD_ROOT = BACKEND_DIR / "uploads"
FRONTEND_URL = os.environ.get("BCV_FRONTEND_URL", "http://localhost:3000")
SEMESTER_LABELS = {
    1: "First Semester",
    2: "Second Semester",
    3: "Third Semester",
    4: "Fourth Semester",
    5: "Fifth Semester",
    6: "Sixth Semester",
    7: "Seventh Semester",
    8: "Eighth Semester",
}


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


def get_certificate_transcript_semesters(certificate):
    """
    Return transcript semesters for the issued certificate.
    """
    if not certificate:
        return []

    semesters = [
        semester
        for semester in storage.all(TranscriptSemester).values()
        if semester.certificate_id == certificate.id
    ]
    semesters.sort(key=lambda item: item.semester_number)
    return semesters


def serialize_transcript_semester(semester):
    """
    Serialize a semester with all subject rows.
    """
    subjects = [
        subject
        for subject in storage.all(TranscriptSubject).values()
        if subject.semester_id == semester.id
    ]
    subjects.sort(key=lambda item: ((item.subject_code or ""), item.subject_name.lower()))

    return {
        "id": semester.id,
        "semester_number": semester.semester_number,
        "semester_name": semester.semester_name,
        "total_marks": round(semester.total_marks, 2),
        "marks_obtained": round(semester.marks_obtained, 2),
        "percentage": round(semester.percentage, 2),
        "gpa": round(semester.gpa, 2),
        "total_credits": round(semester.total_credits, 2),
        "grade": semester.grade,
        "result_status": semester.result_status,
        "subjects": [
            {
                "id": subject.id,
                "subject_code": subject.subject_code,
                "subject_name": subject.subject_name,
                "credits": round(subject.credits, 2),
                "max_marks": round(subject.max_marks, 2),
                "marks_obtained": round(subject.marks_obtained, 2),
                "percentage": round(subject.percentage, 2),
                "grade": subject.grade,
                "grade_points": round(subject.grade_points, 2),
                "result_status": subject.result_status,
            }
            for subject in subjects
        ],
    }


def build_transcript_summary(semester_payloads):
    """
    Calculate overall transcript totals and CGPA from normalized semesters.
    """
    total_marks = sum(item["total_marks"] for item in semester_payloads)
    marks_obtained = sum(item["marks_obtained"] for item in semester_payloads)
    total_credits = sum(item["total_credits"] for item in semester_payloads)
    weighted_points = sum(
        subject["grade_points"] * subject["credits"]
        for item in semester_payloads
        for subject in item["subjects"]
    )
    overall_percentage = (marks_obtained / total_marks * 100) if total_marks else 0
    cgpa = (weighted_points / total_credits) if total_credits else 0
    overall_grade, _ = calculate_grade_details(overall_percentage)
    overall_result = (
        "pass"
        if all(item["result_status"] == "pass" for item in semester_payloads)
        else "fail"
    )

    return {
        "total_marks": round(total_marks, 2),
        "marks_obtained": round(marks_obtained, 2),
        "percentage": round(overall_percentage, 2),
        "total_credits": round(total_credits, 2),
        "cgpa": round(cgpa, 2),
        "grade": overall_grade,
        "result_status": overall_result,
    }


def serialize_certificate(certificate):
    """
    Normalize certificate payloads for the frontend.
    """
    if not certificate:
        return None

    data = certificate.to_dict()
    transcript_semesters = get_certificate_transcript_semesters(certificate)
    serialized_transcript_semesters = [
        serialize_transcript_semester(semester)
        for semester in transcript_semesters
    ]
    data["certificate_pdf_url"] = build_file_url(certificate.certificate_pdf_path)
    data["student_photo_url"] = build_file_url(certificate.student_photo_path)
    data["transcript_pdf_url"] = build_file_url(certificate.transcript_pdf_path)
    data["qr_code_url"] = build_file_url(certificate.qr_code_path)
    data["transcript_semesters"] = serialized_transcript_semesters
    data["transcript_summary"] = (
        build_transcript_summary(serialized_transcript_semesters)
        if serialized_transcript_semesters else None
    )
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


def parse_number(value, field_name):
    """
    Parse and validate a numeric transcript field.
    """
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid {field_name}")


def calculate_grade_details(percentage):
    """
    Map a percentage to a transcript letter grade and GPA points.
    """
    if percentage >= 90:
        return "A+", 4.0
    if percentage >= 85:
        return "A", 3.8
    if percentage >= 80:
        return "A-", 3.7
    if percentage >= 75:
        return "B+", 3.3
    if percentage >= 70:
        return "B", 3.0
    if percentage >= 65:
        return "B-", 2.7
    if percentage >= 60:
        return "C+", 2.3
    if percentage >= 55:
        return "C", 2.0
    if percentage >= 50:
        return "D", 1.7
    return "F", 0.0


def normalize_transcript_payload(raw_payload):
    """
    Validate and normalize the 8-semester transcript payload.
    """
    if not raw_payload:
        raise ValueError("Missing transcript data")

    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError:
        raise ValueError("Transcript data is not valid JSON")

    semesters = payload.get("semesters") if isinstance(payload, dict) else payload
    if not isinstance(semesters, list):
        raise ValueError("Transcript data must include a semesters list")

    normalized_by_number = {}
    for semester_index, semester in enumerate(semesters, start=1):
        if not isinstance(semester, dict):
            raise ValueError(f"Semester {semester_index} is invalid")

        semester_number = semester.get("semester_number", semester_index)
        try:
            semester_number = int(semester_number)
        except (TypeError, ValueError):
            raise ValueError("Semester number must be numeric")

        if semester_number not in SEMESTER_LABELS:
            raise ValueError("Semester number must be between 1 and 8")
        if semester_number in normalized_by_number:
            raise ValueError(f"Duplicate transcript data for semester {semester_number}")

        subjects = semester.get("subjects")
        if not isinstance(subjects, list) or not subjects:
            raise ValueError(f"{SEMESTER_LABELS[semester_number]} must include at least one subject")

        normalized_subjects = []
        total_marks = 0.0
        marks_obtained = 0.0
        total_credits = 0.0
        weighted_grade_points = 0.0

        for row_index, subject in enumerate(subjects, start=1):
            if not isinstance(subject, dict):
                raise ValueError(
                    f"{SEMESTER_LABELS[semester_number]} subject row {row_index} is invalid"
                )

            subject_name = (subject.get("subject_name") or "").strip()
            subject_code = (subject.get("subject_code") or "").strip()
            if not subject_name:
                raise ValueError(
                    f"{SEMESTER_LABELS[semester_number]} subject row {row_index} is missing subject name"
                )

            credits = parse_number(subject.get("credits"), "credits")
            max_marks = parse_number(subject.get("max_marks"), "max marks")
            obtained = parse_number(subject.get("marks_obtained"), "marks obtained")

            if credits <= 0:
                raise ValueError("Credits must be greater than zero")
            if max_marks <= 0:
                raise ValueError("Max marks must be greater than zero")
            if obtained < 0:
                raise ValueError("Marks obtained cannot be negative")
            if obtained > max_marks:
                raise ValueError("Marks obtained cannot exceed max marks")

            percentage = (obtained / max_marks) * 100
            grade, grade_points = calculate_grade_details(percentage)
            result_status = "pass" if percentage >= 50 else "fail"

            normalized_subjects.append({
                "subject_code": subject_code or None,
                "subject_name": subject_name,
                "credits": round(credits, 2),
                "max_marks": round(max_marks, 2),
                "marks_obtained": round(obtained, 2),
                "percentage": round(percentage, 2),
                "grade": grade,
                "grade_points": grade_points,
                "result_status": result_status,
            })

            total_marks += max_marks
            marks_obtained += obtained
            total_credits += credits
            weighted_grade_points += grade_points * credits

        semester_percentage = (marks_obtained / total_marks * 100) if total_marks else 0
        semester_grade, _ = calculate_grade_details(semester_percentage)
        semester_gpa = (weighted_grade_points / total_credits) if total_credits else 0
        semester_result = (
            "pass"
            if all(subject["result_status"] == "pass" for subject in normalized_subjects)
            else "fail"
        )

        normalized_by_number[semester_number] = {
            "semester_number": semester_number,
            "semester_name": SEMESTER_LABELS[semester_number],
            "total_marks": round(total_marks, 2),
            "marks_obtained": round(marks_obtained, 2),
            "percentage": round(semester_percentage, 2),
            "gpa": round(semester_gpa, 2),
            "total_credits": round(total_credits, 2),
            "grade": semester_grade,
            "result_status": semester_result,
            "subjects": normalized_subjects,
        }

    missing_semesters = [
        SEMESTER_LABELS[number]
        for number in SEMESTER_LABELS
        if number not in normalized_by_number
    ]
    if missing_semesters:
        raise ValueError(
            "Transcript data is incomplete. Missing: " + ", ".join(missing_semesters)
        )

    normalized_semesters = [normalized_by_number[number] for number in sorted(normalized_by_number)]
    return normalized_semesters, build_transcript_summary(normalized_semesters)


def replace_certificate_transcript(certificate, student, semester_payloads):
    """
    Replace transcript semesters and subjects for a certificate.
    """
    for existing_semester in get_certificate_transcript_semesters(certificate):
        storage.delete(existing_semester)
    storage.save()

    for semester_payload in semester_payloads:
        semester = TranscriptSemester(
            semester_number=semester_payload["semester_number"],
            semester_name=semester_payload["semester_name"],
            total_marks=semester_payload["total_marks"],
            marks_obtained=semester_payload["marks_obtained"],
            percentage=semester_payload["percentage"],
            gpa=semester_payload["gpa"],
            total_credits=semester_payload["total_credits"],
            grade=semester_payload["grade"],
            result_status=semester_payload["result_status"],
            user_id=student.id,
            certificate_id=certificate.id,
        )
        semester.save()

        for subject_payload in semester_payload["subjects"]:
            subject = TranscriptSubject(
                subject_code=subject_payload["subject_code"],
                subject_name=subject_payload["subject_name"],
                credits=subject_payload["credits"],
                max_marks=subject_payload["max_marks"],
                marks_obtained=subject_payload["marks_obtained"],
                percentage=subject_payload["percentage"],
                grade=subject_payload["grade"],
                grade_points=subject_payload["grade_points"],
                result_status=subject_payload["result_status"],
                semester_id=semester.id,
            )
            subject.save()


def generate_transcript_pdf(student, certificate, transcript_semesters, transcript_summary):
    """
    Generate a styled official transcript PDF and return its relative path.
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            Image,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError as error:
        raise RuntimeError(
            "reportlab is required to generate the official transcript PDF. "
            "Install backend dependencies again."
        ) from error

    destination_dir = ensure_upload_dir("transcripts")
    transcript_filename = f"transcript-{student.id}-{uuid4().hex}.pdf"
    transcript_path = destination_dir / transcript_filename

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="TranscriptTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f766e"),
        alignment=TA_LEFT,
        spaceAfter=10,
    ))
    styles.add(ParagraphStyle(
        name="TranscriptSubtext",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#475569"),
    ))
    styles.add(ParagraphStyle(
        name="TranscriptSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#102217"),
        spaceBefore=10,
        spaceAfter=6,
    ))

    story = []
    document = SimpleDocTemplate(
        str(transcript_path),
        pagesize=A4,
        rightMargin=24,
        leftMargin=24,
        topMargin=26,
        bottomMargin=24,
    )

    photo_path = None
    if certificate.student_photo_path:
        candidate = (UPLOAD_ROOT / certificate.student_photo_path).resolve()
        if candidate.exists():
            photo_path = candidate

    qr_code_path = None
    if certificate.qr_code_path:
        candidate = (UPLOAD_ROOT / certificate.qr_code_path).resolve()
        if candidate.exists():
            qr_code_path = candidate

    header_left = [
        Paragraph("Official Academic Transcript", styles["TranscriptTitle"]),
        Paragraph(student.university_name or "University", styles["TranscriptSubtext"]),
        Paragraph(
            f"Issue Date: {(certificate.completion_data.strftime('%Y-%m-%d') if certificate.completion_data else datetime.utcnow().strftime('%Y-%m-%d'))}",
            styles["TranscriptSubtext"],
        ),
        Paragraph(
            "Digitally registered and preserved through the Blockchain Certificate Verification System.",
            styles["TranscriptSubtext"],
        ),
    ]

    if qr_code_path:
        header_table = Table(
            [[header_left, Image(str(qr_code_path), width=1.05 * inch, height=1.05 * inch)]],
            colWidths=[6.0 * inch, 1.15 * inch],
        )
    else:
        header_table = Table([[header_left]], colWidths=[7.15 * inch])

    header_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#d7e7e5")),
        ("INNERPADDING", (0, 0), (-1, -1), 10),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 10))

    if photo_path:
        student_photo_table = Table(
            [[Image(str(photo_path), width=1.25 * inch, height=1.45 * inch)]],
            colWidths=[7.15 * inch],
        )
        student_photo_table.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(student_photo_table)
        story.append(Spacer(1, 6))

    student_info_rows = [
        ["Student Name", certificate.student_name or "-"],
        ["Registration Number", student.registration_number or "-"],
        ["Email", student.email or "-"],
        ["Department", student.department or "-"],
        ["Program / Degree", student.program_degree or "-"],
        ["Overall Result", transcript_summary["result_status"].title()],
        ["Final CGPA", f'{transcript_summary["cgpa"]:.2f}'],
        ["Overall Percentage", f'{transcript_summary["percentage"]:.2f}%'],
        ["Overall Grade", transcript_summary["grade"]],
    ]
    student_info_table = Table(student_info_rows, colWidths=[1.9 * inch, 5.25 * inch])
    student_info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef7f6")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#102217")),
        ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#24332b")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#d7e7e5")),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#d7e7e5")),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [colors.white, colors.HexColor("#fbfdfd")]),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(student_info_table)
    story.append(Spacer(1, 12))

    summary_table = Table(
        [[
            "Total Marks",
            "Marks Obtained",
            "Credits",
            "Overall %",
            "CGPA",
            "Grade",
            "Result",
        ], [
            f'{transcript_summary["total_marks"]:.2f}',
            f'{transcript_summary["marks_obtained"]:.2f}',
            f'{transcript_summary["total_credits"]:.2f}',
            f'{transcript_summary["percentage"]:.2f}%',
            f'{transcript_summary["cgpa"]:.2f}',
            transcript_summary["grade"],
            transcript_summary["result_status"].title(),
        ]],
        colWidths=[1.05 * inch] * 7,
    )
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f7fbfb")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#d7e7e5")),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#d7e7e5")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    for semester in transcript_semesters:
        story.append(Paragraph(
            f'{semester["semester_name"]}  |  GPA {semester["gpa"]:.2f}  |  Result {semester["result_status"].title()}',
            styles["TranscriptSection"],
        ))
        subject_rows = [[
            "Code",
            "Subject",
            "Credits",
            "Max",
            "Obtained",
            "%",
            "Grade",
            "Result",
        ]]
        for subject in semester["subjects"]:
            subject_rows.append([
                subject["subject_code"] or "-",
                subject["subject_name"],
                f'{subject["credits"]:.2f}',
                f'{subject["max_marks"]:.2f}',
                f'{subject["marks_obtained"]:.2f}',
                f'{subject["percentage"]:.2f}',
                subject["grade"],
                subject["result_status"].title(),
            ])
        subject_rows.append([
            "",
            "Semester Totals",
            f'{semester["total_credits"]:.2f}',
            f'{semester["total_marks"]:.2f}',
            f'{semester["marks_obtained"]:.2f}',
            f'{semester["percentage"]:.2f}',
            semester["grade"],
            semester["result_status"].title(),
        ])

        semester_table = Table(
            subject_rows,
            colWidths=[0.78 * inch, 2.55 * inch, 0.6 * inch, 0.72 * inch, 0.82 * inch, 0.55 * inch, 0.55 * inch, 0.7 * inch],
            repeatRows=1,
        )
        subject_count = len(semester["subjects"])
        semester_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163f3b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BACKGROUND", (0, 1), (-1, subject_count), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, subject_count), [colors.white, colors.HexColor("#f7fbfb")]),
            ("BACKGROUND", (0, subject_count + 1), (-1, subject_count + 1), colors.HexColor("#e8f5f3")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, subject_count + 1), (-1, subject_count + 1), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, subject_count), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.8),
            ("ALIGN", (2, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#d7e7e5")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d7e7e5")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(semester_table)
        story.append(Spacer(1, 8))

    story.append(Spacer(1, 12))
    story.append(Paragraph("Final Academic Summary", styles["TranscriptSection"]))
    story.append(summary_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph(
        "This transcript is issued officially for academic verification and record purposes.",
        styles["TranscriptSubtext"],
    ))

    document.build(story)
    return f"transcripts/{transcript_filename}"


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
    Issue a certificate, save transcript data, register it on chain, and generate files.
    """
    try:
        student = get_student(student_id)
        account = request.form.get("account")
        issue_date = request.form.get("issue_date")
        transcript_payload = request.form.get("transcript_payload")
        certificate_pdf = request.files.get("certificate_pdf")
        student_photo = request.files.get("student_photo")

        if not account:
            abort(400, description="Missing account")
        if not issue_date:
            abort(400, description="Missing issue date")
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

        transcript_semesters, transcript_summary = normalize_transcript_payload(
            transcript_payload
        )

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
        certificate.grade = transcript_summary["grade"]
        certificate.percentage = f'{transcript_summary["percentage"]:.2f}%'
        certificate.completion_data = datetime.strptime(issue_date, "%Y-%m-%d")
        certificate.certificate_pdf_path = save_uploaded_file(
            certificate_pdf, "certificates", student.id
        )
        certificate.student_photo_path = save_uploaded_file(
            student_photo, "photos", student.id
        )
        certificate.save()

        replace_certificate_transcript(certificate, student, transcript_semesters)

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
        certificate.transcript_pdf_path = generate_transcript_pdf(
            student,
            certificate,
            transcript_semesters,
            transcript_summary,
        )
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
            "transcript_pdf_url": build_file_url(certificate.transcript_pdf_path),
            "qr_code_url": build_file_url(certificate.qr_code_path),
        }
    })
