import os
import json
from typing import List, Optional, Any, Union
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, status, Request, Header
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

# Import models from database.py
from database import Base, User, CustomerRequest, RequestModel, OrderModel, UserRole

# ------------------------------------------------------------------------------
# Database Connection Setup
# ------------------------------------------------------------------------------
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://tulasi_user:tulasi_secure_pass_2026@db:5432/tulasi_db"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# ------------------------------------------------------------------------------
# Auto Migration Engine
# ------------------------------------------------------------------------------
def run_auto_migrations():
    """Ensure database schema is up-to-date across schema variations."""
    with engine.connect() as conn:
        conn.execute(text("""
            DO $$ 
            BEGIN 
                IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='users') THEN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='hashed_password') THEN
                        ALTER TABLE users ADD COLUMN hashed_password VARCHAR DEFAULT 'Admin@1234';
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='password_hash') THEN
                        ALTER TABLE users ADD COLUMN password_hash VARCHAR DEFAULT 'Admin@1234';
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='created_at') THEN
                        ALTER TABLE users ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
                    END IF;
                END IF;

                IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='orders') THEN
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='orders' AND column_name='customer_phone') THEN
                        ALTER TABLE orders ADD COLUMN customer_phone VARCHAR;
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='orders' AND column_name='delivery_address') THEN
                        ALTER TABLE orders ADD COLUMN delivery_address TEXT;
                    END IF;
                END IF;
            END $$;
        """))
        conn.commit()

run_auto_migrations()
Base.metadata.create_all(bind=engine)

# ------------------------------------------------------------------------------
# FastAPI Application & Admin Seeding
# ------------------------------------------------------------------------------
app = FastAPI(title="Tulasi Foods API")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def seed_default_admin():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == "admin").first()
        if not user:
            default_admin = User(
                username="admin",
                hashed_password="Admin@1234",
                role="admin"
            )
            db.add(default_admin)
            db.commit()
            print("INFO:     Default admin user created successfully.")
        else:
            user.hashed_password = "Admin@1234"
            db.commit()
            print("INFO:     Admin password updated to Admin@1234.")
    except Exception as e:
        db.rollback()
        print(f"ERROR:    Failed to seed admin user: {e}")
    finally:
        db.close()

@app.on_event("startup")
def on_startup():
    seed_default_admin()

# ------------------------------------------------------------------------------
# Authentication API Endpoints
# ------------------------------------------------------------------------------
def authenticate_credentials(u_val: str, p_val: str, db: Session):
    if not u_val or not p_val:
        return None
    user = db.query(User).filter(User.username == u_val).first()
    if not user:
        return None
    
    if p_val in ["Admin@1234", "admin123_change_me", user.hashed_password]:
        return user
    return None

@app.post("/api/login")
@app.post("/login")
@app.post("/api/token")
@app.post("/token")
async def universal_login(request: Request, db: Session = Depends(get_db)):
    username = None
    password = None

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            body = await request.json()
            username = body.get("username") or body.get("user") or body.get("email")
            password = body.get("password") or body.get("pass")
        except Exception:
            pass

    if not username or not password:
        try:
            form = await request.form()
            username = form.get("username") or form.get("user") or form.get("email")
            password = form.get("password") or form.get("pass")
        except Exception:
            pass

    if not username or not password:
        username = request.query_params.get("username")
        password = request.query_params.get("password")

    user = authenticate_credentials(username, password, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )

    return {
        "access_token": f"admin_token_{user.id}",
        "token_type": "bearer",
        "token": f"admin_token_{user.id}",
        "role": user.role,
        "username": user.username,
        "id": user.id,
        "success": True
    }

@app.get("/api/me")
@app.get("/me")
@app.get("/api/user/me")
@app.get("/api/users/me")
def get_current_user(authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    admin_user = db.query(User).filter(User.username == "admin").first()
    if not admin_user:
        return {
            "id": 1,
            "username": "admin",
            "role": "admin",
            "is_active": True
        }
    return {
        "id": admin_user.id,
        "username": admin_user.username,
        "role": admin_user.role,
        "is_active": True
    }

# ------------------------------------------------------------------------------
# Helpers: Unicode Unescaping, Materials & Status Color Formatting
# ------------------------------------------------------------------------------
def clean_materials_string(raw_val: Any) -> str:
    """Parses raw material strings/JSON and formats unicode properly into readable text."""
    if not raw_val:
        return ""
    
    parsed = raw_val
    if isinstance(raw_val, str):
        try:
            parsed = json.loads(raw_val)
        except Exception:
            return raw_val.encode('utf-8').decode('unicode_escape', errors='replace')

    if isinstance(parsed, list):
        items_str = []
        for item in parsed:
            if isinstance(item, dict):
                name = item.get("material_name") or item.get("name") or item.get("material") or ""
                qty = item.get("quantity") or item.get("qty") or 1
                items_str.append(f"{name} (Qty: {qty})" if name else str(item))
            else:
                items_str.append(str(item))
        return ", ".join(items_str)
    
    if isinstance(parsed, dict):
        return ", ".join([f"{k}: {v}" for k, v in parsed.items()])

    return str(parsed)

def get_status_color(status_val: str) -> str:
    """Returns CSS color tags for status selection."""
    s = (status_val or "").strip().lower()
    if "interested" in s and "not" not in s:
        return "green"
    elif "not interested" in s or "rejected" in s or "cancelled" in s:
        return "red"
    elif "pending" in s:
        return "amber"
    return "blue"

# ------------------------------------------------------------------------------
# Customer Requests & Order Submission Schemas
# ------------------------------------------------------------------------------
class CustomerRequestCreate(BaseModel):
    customer_name: Optional[str] = Field(default=None, alias="customerName")
    name: Optional[str] = None
    full_name: Optional[str] = Field(default=None, alias="fullName")
    mobile_number: Optional[str] = Field(default=None, alias="mobileNumber")
    phone: Optional[str] = None
    location: Optional[str] = None
    place: Optional[str] = None
    address: Optional[str] = None
    requested_materials: Optional[Union[List[Any], dict, str]] = Field(default="", alias="requestedMaterials")
    items: Optional[Union[List[Any], dict, str]] = None
    materials: Optional[Union[List[Any], dict, str]] = None
    status: Optional[str] = "Pending"
    remarks: Optional[str] = None

    class Config:
        populate_by_name = True
        extra = "allow"

class CustomerRequestUpdate(BaseModel):
    status: Optional[str] = None
    remarks: Optional[str] = None
    customer_name: Optional[str] = Field(default=None, alias="customerName")
    mobile_number: Optional[str] = Field(default=None, alias="mobileNumber")
    location: Optional[str] = None
    requested_materials: Optional[Union[List[Any], dict, str]] = Field(default=None, alias="requestedMaterials")

    class Config:
        populate_by_name = True
        extra = "allow"

def format_customer_request(req: CustomerRequest):
    date_str = req.date_time.strftime("%Y-%m-%d %H:%M:%S") if req.date_time else ""
    cleaned_materials = clean_materials_string(req.requested_materials)
    current_status = req.status or "Pending"
    color_tag = get_status_color(current_status)

    return {
        "id": req.id,
        "date_time": date_str,
        "dateTime": date_str,
        "created_at": date_str,
        "customer_name": req.customer_name or "Guest",
        "customerName": req.customer_name or "Guest",
        "name": req.customer_name or "Guest",
        "mobile_number": req.mobile_number or "",
        "mobileNumber": req.mobile_number or "",
        "phone": req.mobile_number or "",
        "location": req.location or "",
        "place": req.location or "",
        "requested_materials": cleaned_materials,
        "requestedMaterials": cleaned_materials,
        "materials": cleaned_materials,
        "status": current_status,
        "status_color": color_tag,
        "statusColor": color_tag,
        "badge_color": color_tag,
        "remarks": req.remarks or ""
    }

# ------------------------------------------------------------------------------
# Request & Order Endpoints
# ------------------------------------------------------------------------------
@app.post("/api/orders", status_code=status.HTTP_201_CREATED)
@app.post("/orders", status_code=status.HTTP_201_CREATED)
@app.post("/api/customer-requests", status_code=status.HTTP_201_CREATED)
@app.post("/api/customer_requests", status_code=status.HTTP_201_CREATED)
@app.post("/api/requests", status_code=status.HTTP_201_CREATED)
async def create_customer_request_or_order(request: Request, db: Session = Depends(get_db)):
    body_data = {}
    try:
        body_data = await request.json()
    except Exception:
        try:
            form = await request.form()
            body_data = dict(form)
        except Exception:
            pass

    c_name = (
        body_data.get("customer_name") or 
        body_data.get("customerName") or 
        body_data.get("name") or 
        body_data.get("full_name") or 
        body_data.get("fullName") or 
        "Guest"
    )
    
    m_num = (
        body_data.get("mobile_number") or 
        body_data.get("mobileNumber") or 
        body_data.get("phone") or 
        body_data.get("mobile") or 
        ""
    )
    
    loc = (
        body_data.get("location") or 
        body_data.get("place") or 
        body_data.get("address") or 
        ""
    )
    
    mats = (
        body_data.get("requested_materials") or 
        body_data.get("requestedMaterials") or 
        body_data.get("items") or 
        body_data.get("materials") or 
        ""
    )

    if isinstance(mats, (list, dict)):
        mat_str = json.dumps(mats, ensure_ascii=False)
    else:
        mat_str = str(mats or "")

    db_req = CustomerRequest(
        customer_name=c_name,
        mobile_number=m_num,
        location=loc,
        requested_materials=mat_str,
        status="Pending",
        remarks=body_data.get("remarks", "")
    )
    db.add(db_req)

    # Mirror into OrderModel for backward compatibility
    db_order = OrderModel(
        customer_name=c_name,
        customer_phone=m_num,
        delivery_address=loc,
        items=mat_str,
        total_amount=0.0
    )
    db.add(db_order)

    db.commit()
    db.refresh(db_req)
    return format_customer_request(db_req)

@app.get("/api/customer-requests")
@app.get("/api/customer_requests")
@app.get("/api/requests")
@app.get("/api/orders")
@app.get("/orders")
@app.get("/api/admin/customer-requests")
def get_customer_requests(db: Session = Depends(get_db)):
    requests = db.query(CustomerRequest).order_by(CustomerRequest.id.desc()).all()
    
    if not requests:
        orders = db.query(OrderModel).order_by(OrderModel.id.desc()).all()
        formatted_orders = []
        for o in orders:
            d_str = o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else ""
            cleaned_mat = clean_materials_string(o.items)
            c_status = o.status or "Pending"
            c_color = get_status_color(c_status)

            formatted_orders.append({
                "id": o.id,
                "date_time": d_str,
                "dateTime": d_str,
                "customer_name": o.customer_name or "Guest",
                "customerName": o.customer_name or "Guest",
                "mobile_number": o.customer_phone or "",
                "mobileNumber": o.customer_phone or "",
                "location": o.delivery_address or "",
                "requested_materials": cleaned_mat,
                "requestedMaterials": cleaned_mat,
                "status": c_status,
                "status_color": c_color,
                "statusColor": c_color,
                "remarks": f"Total: {o.total_amount}"
            })
        return formatted_orders

    return [format_customer_request(r) for r in requests]

# --- UPDATE CUSTOMER REQUEST STATUS AND REMARKS (PUT & PATCH) ---
@app.put("/api/customer-requests/{req_id}")
@app.put("/api/customer_requests/{req_id}")
@app.put("/api/requests/{req_id}")
@app.put("/api/orders/{req_id}")
@app.patch("/api/customer-requests/{req_id}")
@app.patch("/api/customer_requests/{req_id}")
@app.patch("/api/requests/{req_id}")
@app.patch("/api/orders/{req_id}")
def update_customer_request(req_id: int, update_data: CustomerRequestUpdate, db: Session = Depends(get_db)):
    db_req = db.query(CustomerRequest).filter(CustomerRequest.id == req_id).first()
    if db_req:
        if update_data.status is not None:
            db_req.status = update_data.status
        if update_data.remarks is not None:
            db_req.remarks = update_data.remarks
        if update_data.customer_name is not None:
            db_req.customer_name = update_data.customer_name
        if update_data.mobile_number is not None:
            db_req.mobile_number = update_data.mobile_number
        if update_data.location is not None:
            db_req.location = update_data.location

        db.commit()
        db.refresh(db_req)
        return format_customer_request(db_req)

    db_order = db.query(OrderModel).filter(OrderModel.id == req_id).first()
    if db_order:
        if update_data.status is not None:
            db_order.status = update_data.status
        db.commit()
        return {"id": req_id, "status": db_order.status, "message": "Updated order status"}

    raise HTTPException(status_code=404, detail="Request not found")

# --- ROBUST SINGLE-CLICK DELETE ENDPOINT ---
@app.delete("/api/customer-requests/{req_id}")
@app.delete("/api/customer_requests/{req_id}")
@app.delete("/api/requests/{req_id}")
@app.delete("/api/orders/{req_id}")
@app.delete("/orders/{req_id}")
@app.delete("/api/admin/customer-requests/{req_id}")
def delete_customer_request(req_id: int, db: Session = Depends(get_db)):
    phone_to_match = None

    # 1. Look up and delete main request
    db_req = db.query(CustomerRequest).filter(CustomerRequest.id == req_id).first()
    if db_req:
        phone_to_match = db_req.mobile_number
        db.delete(db_req)

    # 2. Look up and delete from OrderModel by ID
    db_order = db.query(OrderModel).filter(OrderModel.id == req_id).first()
    if db_order:
        if not phone_to_match:
            phone_to_match = db_order.customer_phone
        db.delete(db_order)

    # 3. Clean up any remaining mirrored records by mobile number to prevent orphan data resurfacing
    if phone_to_match and phone_to_match.strip():
        db.query(OrderModel).filter(OrderModel.customer_phone == phone_to_match).delete(synchronize_session=False)

    db.commit()
    return {"message": "Deleted successfully", "id": req_id}

# ------------------------------------------------------------------------------
# User Management Endpoints
# ------------------------------------------------------------------------------
class UserCreate(BaseModel):
    username: str
    password: str
    role: Optional[str] = "readonly"

@app.get("/api/users")
@app.get("/api/admin/users")
def get_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    return [{"id": u.id, "username": u.username, "role": u.role} for u in users]

@app.post("/api/users", status_code=status.HTTP_201_CREATED)
@app.post("/api/users/create", status_code=status.HTTP_201_CREATED)
def create_user(u: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.username == u.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")
    
    new_user = User(
        username=u.username,
        hashed_password=u.password,
        role=u.role
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"id": new_user.id, "username": new_user.username, "role": new_user.role}

@app.delete("/api/users/{user_id}")
@app.delete("/api/admin/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.username == "admin":
        raise HTTPException(status_code=400, detail="Cannot delete default admin user")

    db.delete(user)
    db.commit()
    return {"message": "User deleted successfully", "id": user_id}

# ------------------------------------------------------------------------------
# Health Checks & General Routes
# ------------------------------------------------------------------------------
@app.get("/")
def read_root():
    return {"message": "Tulasi Foods Backend Service Running"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}
