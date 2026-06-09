#!/usr/bin/python3
"""
Transcript semester model.
"""
from sqlalchemy import Column, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.models.base_model import BaseModel, Base


class TranscriptSemester(BaseModel, Base):
    """
    Stores one semester summary for a student's issued transcript.
    """
    __tablename__ = "transcript_semesters"

    semester_number = Column(Integer, nullable=False)
    semester_name = Column(String(64), nullable=False)
    total_marks = Column(Float, nullable=False, default=0)
    marks_obtained = Column(Float, nullable=False, default=0)
    percentage = Column(Float, nullable=False, default=0)
    gpa = Column(Float, nullable=False, default=0)
    total_credits = Column(Float, nullable=False, default=0)
    grade = Column(String(12), nullable=False, default="F")
    result_status = Column(String(32), nullable=False, default="fail")
    user_id = Column(String(60), ForeignKey("users.id"), nullable=False)
    certificate_id = Column(String(60), ForeignKey("certificates.id"), nullable=False)

    subjects = relationship(
        "TranscriptSubject",
        backref="semester",
        lazy="dynamic",
        cascade="all, delete, delete-orphan",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
