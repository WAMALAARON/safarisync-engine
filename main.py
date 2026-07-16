from fastapi import FastAPI, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
import models
from database import engine, SessionLocal

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="SafariSync API", version="1.0.0")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/")
def root():
    return {"message": "SafariSync API is running!"}


# STEP 1: The Handshake 
@app.post("/api/v1/escrow/initiate", status_code=status.HTTP_201_CREATED)
def initiate_escrow(
    tourist_email: str,
    operator_id: str,
    total_amount: float,
    permit_fee: float = 0.0,
    currency: str = "USD",
    idempotency_key: str = Header(None, description="Unique key to prevent duplicate contracts"),
    db: Session = Depends(get_db)
):
    if idempotency_key:
        existing_contract = db.query(models.Transaction).filter(models.Transaction.idempotency_key == idempotency_key).first()
        if existing_contract:
            return {
                "message": "Duplicate request caught! Returning existing contract.",
                "transaction_id": existing_contract.transaction_id,
                "status": existing_contract.status,
                "total_amount": existing_contract.total_amount,
                "permit_fee_locked": existing_contract.permit_fee,
                "currency": existing_contract.currency
            }

    if total_amount <= 0:
        raise HTTPException(status_code=400, detail="Total amount must be greater than zero.")
    if permit_fee >= total_amount:
        raise HTTPException(status_code=400, detail="Permit fee cannot be greater than or equal to total.")

    new_escrow = models.Transaction(
        tourist_email=tourist_email,
        operator_id=operator_id,
        total_amount=total_amount,
        permit_fee=permit_fee,
        currency=currency,
        status="Pending",
        idempotency_key=idempotency_key
    )

    db.add(new_escrow)
    db.commit()
    db.refresh(new_escrow)

    return {
        "message": "SafariSync Escrow Contract Successfully Initiated",
        "transaction_id": new_escrow.transaction_id,
        "status": new_escrow.status,
        "total_amount": new_escrow.total_amount,
        "permit_fee_locked": new_escrow.permit_fee,
        "currency": new_escrow.currency
    }


# STEP 2 & 3: Payment Vault Confirmation
@app.post("/api/v1/escrow/verify-payment/{transaction_id}")
def verify_payment(transaction_id: str, db: Session = Depends(get_db)):
    escrow = db.query(models.Transaction).filter(models.Transaction.transaction_id == transaction_id).first()
    if not escrow:
        raise HTTPException(status_code=404, detail="Escrow contract not found.")
    if escrow.status != "Pending":
        raise HTTPException(status_code=400, detail=f"Transaction already '{escrow.status}'.")

    escrow.status = "Secured"
    db.commit()
    db.refresh(escrow)

    return {
        "message": "Payment verified by gateway! Funds split applied.",
        "transaction_id": escrow.transaction_id,
        "current_status": escrow.status,
        "financial_breakdown": {
            "total_captured": escrow.total_amount,
            "released_to_operator_for_permits": escrow.permit_fee, 
            "held_securely_in_escrow_vault": escrow.total_amount - escrow.permit_fee, 
            "currency": escrow.currency
        }
    }


# STEP 4: Milestone Release
@app.post("/api/v1/escrow/release/{transaction_id}")
def release_funds(transaction_id: str, db: Session = Depends(get_db)):
    escrow = db.query(models.Transaction).filter(models.Transaction.transaction_id == transaction_id).first()
    if not escrow:
        raise HTTPException(status_code=404, detail="Escrow contract not found.")
    if escrow.status != "Secured":
        raise HTTPException(status_code=400, detail=f"Cannot release funds. Current status is '{escrow.status}'.")

    escrow.status = "Completed"
    db.commit()
    db.refresh(escrow)

    return {
        "message": "Safari completed! Funds disbursed to the operator.",
        "transaction_id": escrow.transaction_id,
        "final_status": escrow.status,
        "payout_summary": {
            "amount_disbursed_now": escrow.total_amount - escrow.permit_fee,
            "currency": escrow.currency
        }
    }


# STEP 5: Log Timeline Updates
@app.post("/api/v1/escrow/update/{transaction_id}")
def add_trip_update(
    transaction_id: str,
    update_type: str,
    message: str,
    db: Session = Depends(get_db)
):
    escrow = db.query(models.Transaction).filter(models.Transaction.transaction_id == transaction_id).first()
    if not escrow:
        raise HTTPException(status_code=404, detail="Escrow contract not found.")

    new_update = models.TripUpdate(
        transaction_id=transaction_id,
        update_type=update_type,
        message=message
    )
    
    db.add(new_update)
    db.commit()
    db.refresh(new_update)

    return {
        "message": "Trip update successfully logged!",
        "transaction_id": transaction_id,
        "update_timeline": {
            "type": new_update.update_type,
            "details": new_update.message,
            "timestamp": new_update.timestamp
        }
    }


# 🚀 NEW STEP: Retrieve Full Contract & Timeline Tracker
@app.get("/api/v1/escrow/tracker/{transaction_id}")
def get_escrow_tracker(transaction_id: str, db: Session = Depends(get_db)):
    # Find the contract
    escrow = db.query(models.Transaction).filter(models.Transaction.transaction_id == transaction_id).first()
    if not escrow:
        raise HTTPException(status_code=404, detail="Escrow contract not found.")

    # Format the timeline updates into a clean list
    timeline = []
    for update in escrow.updates:
        timeline.append({
            "type": update.update_type,
            "message": update.message,
            "timestamp": update.timestamp
        })

    # Return the master payload
    return {
        "transaction_id": escrow.transaction_id,
        "status": escrow.status,
        "financials": {
            "total_amount": escrow.total_amount,
            "permit_fee_locked": escrow.permit_fee,
            "currency": escrow.currency
        },
        "timeline": timeline # 📍 Here is our beautiful trust timeline!
    }