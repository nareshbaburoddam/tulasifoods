from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import List
from datetime import datetime

import database

app = FastAPI(title="Tulasi Foods & Businesses API", version="1.0.0")

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust in production if needed
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Database tables
@app.on_event("startup")
def startup_db():
    database.init_db()

# --- Pydantic Schemas for Validation ---

class ItemSchema(BaseModel):
    material_name: str = Field(..., example="Pani Puri Box (200 Puris)")
    quantity: int = Field(..., gt=0, example=2)

class OrderCreateSchema(BaseModel):
    name: str = Field(..., min_length=2, example="Rajesh Kumar")
    mobile_number: str = Field(..., min_length=10, max_length=15, example="9876543210")
    place: str = Field(..., min_length=2, example="Jayanagar, Bangalore")
    items: List[ItemSchema]

class ItemResponseSchema(ItemSchema):
    id: int
    class Config:
        from_attributes = True

class OrderResponseSchema(BaseModel):
    id: int
    name: str
    mobile_number: str
    place: str
    created_at: datetime
    items: List[ItemResponseSchema]

    class Config:
        from_attributes = True

# --- API Endpoints ---

@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "Tulasi Foods Backend"}

@app.post("/api/orders", response_model=OrderResponseSchema, status_code=status.HTTP_201_CREATED, tags=["Orders"])
def create_order(order_data: OrderCreateSchema, db: Session = Depends(database.get_db)):
    """
    Submit customer purchase or enquiry details along with selected materials and quantities.
    """
    if not order_data.items:
        raise HTTPException(
            status_code=400, 
            detail="Order must contain at least one material item."
        )

    # Save customer order
    new_order = database.CustomerOrder(
        name=order_data.name,
        mobile_number=order_data.mobile_number,
        place=order_data.place
    )
    db.add(new_order)
    db.commit()
    db.refresh(new_order)

    # Save associated materials
    for item in order_data.items:
        order_item = database.OrderItem(
            order_id=new_order.id,
            material_name=item.material_name,
            quantity=item.quantity
        )
        db.add(order_item)

    db.commit()
    db.refresh(new_order)
    return new_order

@app.get("/api/admin/orders", response_model=List[OrderResponseSchema], tags=["Admin GUI"])
def get_all_orders(db: Session = Depends(database.get_db)):
    """
    Fetch all customer purchase requests for the Admin Dashboard GUI.
    """
    orders = db.query(database.CustomerOrder).order_by(database.CustomerOrder.created_at.desc()).all()
    return orders
