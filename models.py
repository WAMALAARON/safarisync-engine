from sqlalchemy import Column, Integer, String, Float
from database import Base

# Table 1: Your Users (Clients, Drivers, etc.)
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    role = Column(String) 

# Table 2: The Escrow Engine (For the Investor Pitch)
class EscrowTransaction(Base):
    __tablename__ = "escrow_transactions"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer)
    total_amount = Column(Float)
    status = Column(String)
    destination_vendor = Column(String)