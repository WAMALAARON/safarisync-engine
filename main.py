from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
import models
from database import SessionLocal, engine
import stripe

# 1. SETUP
stripe.api_key = "sk_test_51TtQTaHtQZGeGBbjHTHDo94XE1A0SuZVO1u9kFC1e51e9gIaFBorhyxVNiqvvaiQk1qcweVlo5EmJgdN8rBF1rJ800M4IPbkPF"

models.Base.metadata.create_all(bind=engine)
app = FastAPI()
templates = Jinja2Templates(directory="templates")

# Dependency for database access
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 2. API ENDPOINTS
@app.get("/")
def read_root():
    return {"message": "SafariSync API is running!"}

@app.post("/escrow/deposit/")
def create_deposit(client_id: int, amount: float, vendor: str, db: Session = Depends(get_db)):
    try:
        payment_intent = stripe.PaymentIntent.create(
            amount=int(amount * 100),
            currency="usd",
            capture_method="manual",
            description=f"SafariSync Escrow Hold for {vendor}"
        )

        new_transaction = models.EscrowTransaction(
            client_id=client_id,
            total_amount=amount,
            status="held_in_escrow",
            destination_vendor=vendor
        )
        
        db.add(new_transaction)
        db.commit()
        db.refresh(new_transaction)
        
        return {
            "success": True, 
            "message": f"${amount} secured in escrow via Stripe for {vendor}.", 
            "stripe_payment_id": payment_intent.id,
            "transaction_id": new_transaction.id
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/escrow/payout/{transaction_id}")
def process_payout(transaction_id: int, db: Session = Depends(get_db)):
    transaction = db.query(models.EscrowTransaction).filter(models.EscrowTransaction.id == transaction_id).first()
    
    if not transaction:
        return {"error": "Transaction not found"}
    if transaction.status == "paid_out":
        return {"error": "Money has already been paid out!"}

    total = transaction.total_amount
    transaction.status = "paid_out"
    db.commit()
    
    return {
        "success": True,
        "message": "Funds successfully split and distributed.",
        "payouts": {
            "lodge_cut": total * 0.60,
            "driver_cut": total * 0.15,
            "safarisync_profit": total * 0.25
        }
    }

# 3. DASHBOARD ENDPOINT (UPGRADED)
@app.get("/dashboard", response_class=HTMLResponse)
def show_dashboard(request: Request, db: Session = Depends(get_db)):
    transactions = db.query(models.EscrowTransaction).all()
    
    # --- NEW REVENUE TRACKER MATH ---
    # 1. Total Volume: Sum of all money ever secured in the system
    total_volume = sum(tx.total_amount for tx in transactions)
    
    # 2. SafariSync Profit: 25% of only the transactions that have been paid out
    total_profit = sum(tx.total_amount * 0.25 for tx in transactions if tx.status == "paid_out")
    
    return templates.TemplateResponse(
        request=request, 
        name="index.html", 
        context={
            "transactions": transactions,
            "total_volume": total_volume,
            "total_profit": total_profit
        }
    )