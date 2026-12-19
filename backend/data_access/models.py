import os
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import (BigInteger, Column, Date, DateTime, ForeignKey, Integer, String, Text, create_engine)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

load_dotenv()
engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///./donasi.db"), pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()

def as_dict(o):
    return {c.name: (v.isoformat() if hasattr(v, "isoformat") else v)
            for c in o.__table__.columns for v in [getattr(o, c.name)] if c.name != "password"}

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    password = Column(String(200), nullable=False)
    role = Column(String(10), default="donor", nullable=False)

class Program(Base):
    __tablename__ = "programs"
    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    category = Column(String(40), nullable=False)
    location = Column(String(120))
    description = Column(Text)
    needs = Column(Text)
    target = Column(BigInteger, nullable=False)
    start_date = Column(Date)
    deadline = Column(Date)
    photo = Column(String(255))
    status = Column(String(10), default="active", nullable=False)

class Donation(Base):
    __tablename__ = "donations"
    id = Column(Integer, primary_key=True)
    token = Column(String(36), unique=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False)
    amount = Column(BigInteger, nullable=False)
    method = Column(String(20), nullable=False)
    proof = Column(String(255))
    status = Column(String(12), default="pending", nullable=False)
    created_at = Column(DateTime, default=datetime.now)
    user = relationship("User"); program = relationship("Program")

class Recipient(Base):
    __tablename__ = "recipients"
    id = Column(Integer, primary_key=True)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=True)
    program = relationship("Program")
    name = Column(String(120), nullable=False)
    location = Column(String(120))
    contact = Column(String(60))
    need_type = Column(String(80))
    recipient_type = Column(String(100))
    reason = Column(Text)
    note = Column(Text)
class Distribution(Base):
    __tablename__ = "distributions"
    id = Column(Integer, primary_key=True)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False)
    recipient_id = Column(Integer, ForeignKey("recipients.id"), nullable=False)
    aid_type = Column(String(80), nullable=False)
    amount = Column(BigInteger, nullable=False)
    date = Column(Date, nullable=False)
    location = Column(String(120)); note = Column(Text)
    distribution_type = Column(String(20), default="money", nullable=False)
    item_name = Column(String(120))
    quantity = Column(Integer)
    status = Column(String(20), default="pending", nullable=False)
    officer = Column(String(120))
    verified_at = Column(DateTime)
    program = relationship("Program"); recipient = relationship("Recipient")
    proofs = relationship("DistributionProof", cascade="all, delete-orphan")

class DistributionProof(Base):
    __tablename__ = "distribution_proofs"
    id = Column(Integer, primary_key=True)
    distribution_id = Column(Integer, ForeignKey("distributions.id"), nullable=False)
    file = Column(String(255), nullable=False)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String(60), nullable=False)
    detail = Column(Text); ip = Column(String(45))
    created_at = Column(DateTime, default=datetime.now)
    user = relationship("User")



class FundTransfer(Base):
    __tablename__ = "fund_transfers"

    id = Column(Integer, primary_key=True)
    source_program_id = Column(
        Integer, ForeignKey("programs.id"), nullable=False
    )
    destination_program_id = Column(
        Integer, ForeignKey("programs.id"), nullable=False
    )
    admin_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(BigInteger, nullable=False)
    note = Column(Text)
    created_at = Column(DateTime, default=datetime.now, nullable=False)

    source_program = relationship(
        "Program", foreign_keys=[source_program_id]
    )
    destination_program = relationship(
        "Program", foreign_keys=[destination_program_id]
    )
    admin = relationship("User")
