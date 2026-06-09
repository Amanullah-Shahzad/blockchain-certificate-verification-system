#!/usr/bin/python3
"""
Transcript subject model.
"""
from sqlalchemy import Column, Float, ForeignKey, String

from app.models.base_model import BaseModel, Base


class TranscriptSubject(BaseModel, Base):
    """
    Stores subject-level marks and calculated results for a semester.
    """
    __tablename__ = "transcript_subjects"

    subject_code = Column(String(64), nullable=True)
    subject_name = Column(String(255), nullable=False)
    credits = Column(Float, nullable=False, default=0)
    max_marks = Column(Float, nullable=False, default=100)
    marks_obtained = Column(Float, nullable=False, default=0)
    percentage = Column(Float, nullable=False, default=0)
    grade = Column(String(12), nullable=False, default="F")
    grade_points = Column(Float, nullable=False, default=0)
    result_status = Column(String(32), nullable=False, default="fail")
    semester_id = Column(String(60), ForeignKey("transcript_semesters.id"), nullable=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
