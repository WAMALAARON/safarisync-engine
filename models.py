from sqlalchemy import Column, String, Float, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from database import Base
import uuid
import datetime

class Transaction(Base):
    __tablename__ = "transactions"

    transaction_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    tourist_email = Column(String, index=True)
    operator_id = Column(String, index=True)
    total_amount = Column(Float)
    permit_fee = Column(Float)
    currency = Column(String, default="USD")
    status = Column(String, default="Pending")
    idempotency_key = Column(String, unique=True, index=True, nullable=True) 
    
    # 🔗 THE LINK: Connects the contract to its timeline updates
    updates = relationship("TripUpdate", back_populates="transaction")

# 📸 THE NEW TABLE: The "Uber" timeline feature
class TripUpdate(Base):
    __tablename__ = "trip_updates"

    update_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    transaction_id = Column(String, ForeignKey("transactions.transaction_id"))
    update_type = Column(String) # e.g., "Permit Secured", "Vehicle Ready"
    message = Column(String)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

    transaction = relationship("Transaction", back_populates="updates")