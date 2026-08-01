import os
from typing import List, Optional
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import init_db, get_db, CustomerOrder, OrderItem

app = FastAPI(title="Tulasi Foods API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database tables on startup
init_db()


# --- Pydantic Schemas ---
class OrderItemCreate(BaseModel):
    material_name: str
    quantity: int = 1

class OrderCreate(BaseModel):
    name: str
    mobile_number: str
    place: str
    items: List[OrderItemCreate]

class OrderUpdate(BaseModel):
    status: Optional[str] = None
    remarks: Optional[str] = None

class OrderItemResponse(BaseModel):
    id: int
    material_name: str
    quantity: int

    class Config:
        from_attributes = True

class OrderResponse(BaseModel):
    id: int
    name: str
    mobile_number: str
    place: str
    status: str
    remarks: Optional[str] = ""
    created_at: datetime
    items: List[OrderItemResponse]

    class Config:
        from_attributes = True


# --- API Routes ---

@app.post("/api/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(order_data: OrderCreate, db: Session = Depends(get_db)):
    db_order = CustomerOrder(
        name=order_data.name,
        mobile_number=order_data.mobile_number,
        place=order_data.place,
        status="Pending",
        remarks=""
    )
    db.add(db_order)
    db.flush()

    for item in order_data.items:
        db_item = OrderItem(
            order_id=db_order.id,
            material_name=item.material_name,
            quantity=item.quantity
        )
        db.add(db_item)

    db.commit()
    db.refresh(db_order)
    return db_order


@app.get("/api/admin/orders", response_model=List[OrderResponse])
def get_admin_orders(db: Session = Depends(get_db)):
    orders = db.query(CustomerOrder).order_by(CustomerOrder.id.desc()).all()
    return orders


@app.patch("/api/admin/orders/{order_id}", response_model=OrderResponse)
def update_order_status_remarks(order_id: int, update_data: OrderUpdate, db: Session = Depends(get_db)):
    order = db.query(CustomerOrder).filter(CustomerOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Customer record not found")

    if update_data.status is not None:
        order.status = update_data.status
    if update_data.remarks is not None:
        order.remarks = update_data.remarks

    db.commit()
    db.refresh(order)
    return order


@app.delete("/api/admin/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(CustomerOrder).filter(CustomerOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Customer record not found")

    db.delete(order)
    db.commit()
    return None
