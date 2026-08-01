import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Enum, DateTime, ForeignKey, Text, Float
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class UserRole(str, enum.Enum):
    ADMIN = "admin"
    READONLY = "readonly"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False, default="Admin@1234")
    role = Column(String, default=UserRole.ADMIN, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class CustomerRequest(Base):
    __tablename__ = "customer_requests"

    id = Column(Integer, primary_key=True, index=True)
    date_time = Column(DateTime, default=datetime.utcnow)
    customer_name = Column(String, nullable=False)
    mobile_number = Column(String, nullable=False)
    location = Column(String, nullable=False)
    requested_materials = Column(Text, nullable=False)
    status = Column(String, default="Pending")
    remarks = Column(Text, nullable=True)

# ------------------------------------------------------------------------------
# Legacy / Extended Models (Preserves Old Data Schema)
# ------------------------------------------------------------------------------
class RequestModel(Base):
    __tablename__ = "requests"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class OrderModel(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    customer_name = Column(String, index=True, nullable=True)
    customer_phone = Column(String, nullable=True)
    delivery_address = Column(Text, nullable=True)
    items = Column(Text, nullable=True)
    total_amount = Column(Float, default=0.0)
    status = Column(String, default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
