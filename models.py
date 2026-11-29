import datetime
import uuid
from typing import Optional, List
from sqlalchemy import create_engine, Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

Base = declarative_base()

class RawItem(Base):
    __tablename__ = "raw_items"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source = Column(String(50), nullable=False)  # 'paste', 'share', 'alert', 'startup'
    url = Column(String(500), nullable=True)
    raw_text = Column(Text, nullable=False)
    text_hash = Column(String(64), unique=True, nullable=False)  # SHA-256
    received_at = Column(DateTime, default=datetime.datetime.utcnow)
    jobs = relationship("Job", back_populates="raw_item", cascade="all, delete-orphan")

class Job(Base):
    __tablename__ = "jobs"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    raw_item_id = Column(String(36), ForeignKey("raw_items.id"), nullable=True)
    company = Column(String(150), nullable=False)
    title = Column(String(150), nullable=False)
    location = Column(String(150), default="Remote / India")
    work_mode = Column(String(50), default="Remote")
    exp_min = Column(Float, default=0.0)
    exp_max = Column(Float, default=3.0)
    posted_date = Column(DateTime, nullable=True)
    is_date_unknown = Column(Boolean, default=False)
    is_older_than_14d = Column(Boolean, default=False)
    must_have_skills = Column(Text, default="[]")  # JSON encoded list
    nice_to_have_skills = Column(Text, default="[]")
    jd_clean_text = Column(Text, nullable=False)
    fit_score = Column(Integer, default=75)
    fit_reasons = Column(Text, default="[]")  # JSON encoded list
    hard_mismatches = Column(Text, default="[]")
    status = Column(String(50), default="AWAITING_APPROVAL")  # AWAITING_APPROVAL, APPROVED, SKIPPED, SENT
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    raw_item = relationship("RawItem", back_populates="jobs")
    contacts = relationship("Contact", back_populates="job", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")

class Contact(Base):
    __tablename__ = "contacts"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    job_id = Column(String(36), ForeignKey("jobs.id"), nullable=False)
    type = Column(String(20), nullable=False)  # 'EMAIL' or 'LINK'
    value = Column(String(500), nullable=False)
    is_founder = Column(Boolean, default=False)
    source_snippet = Column(Text, nullable=True)
    confidence = Column(Float, default=1.0)

    job = relationship("Job", back_populates="contacts")

class Application(Base):
    __tablename__ = "applications"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    job_id = Column(String(36), ForeignKey("jobs.id"), nullable=False)
    method = Column(String(20), nullable=False)  # 'EMAIL' or 'LINK'
    resume_path = Column(String(500), nullable=False)
    subject = Column(String(250), nullable=False)
    body_text = Column(Text, nullable=False)
    body_html = Column(Text, nullable=False)
    gmail_draft_id = Column(String(100), nullable=True)
    gmail_message_id = Column(String(100), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    sent_at = Column(DateTime, nullable=True)
    status = Column(String(50), default="PENDING")

    job = relationship("Job", back_populates="applications")

class SendLog(Base):
    __tablename__ = "send_log"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recipient_email = Column(String(150), nullable=False)
    company_name = Column(String(150), nullable=False)
    sent_at = Column(DateTime, default=datetime.datetime.utcnow)

# Database Setup
DB_PATH = "/home/ubuntu/job_assistant/assistant.db"
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)
