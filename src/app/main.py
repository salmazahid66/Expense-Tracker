from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import Expense, User, get_db, init_db
from .security import create_token, decode_token, hash_password, verify_password

STATIC_DIR = Path(__file__).parent / "static"
MONTH = r"^\d{4}-(0[1-9]|1[0-2])$"
Category = Literal["Food", "Transport", "Rent", "Bills", "Shopping", "Health", "Fun", "Other"]
bearer = HTTPBearer(auto_error=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Expense Tracker API", version="1.0.0", lifespan=lifespan)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(min_length=8, max_length=128)


class ExpenseIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0, le=1_000_000_000)
    category: Category
    spent_on: date
    note: str = Field("", max_length=300)


class ExpenseOut(ExpenseIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    user_id = decode_token(creds.credentials) if creds else None
    user = db.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
    return user


def month_bounds(month: str) -> tuple[date, date]:
    y, m = int(month[:4]), int(month[5:])
    return date(y, m, 1), date(y + (m == 12), m % 12 + 1, 1)


def owned(db: Session, user: User, expense_id: int) -> Expense:
    e = db.get(Expense, expense_id)
    if not e or e.user_id != user.id:
        raise HTTPException(404, "Expense not found.")
    return e


@app.post("/api/auth/register", status_code=201)
def register(c: Credentials, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.username == c.username.lower())):
        raise HTTPException(409, "That username is taken.")
    db.add(User(username=c.username.lower(), password_hash=hash_password(c.password)))
    db.commit()
    return {"detail": "Account created."}


@app.post("/api/auth/login")
def login(c: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == c.username.lower()))
    if not user or not verify_password(c.password, user.password_hash):
        raise HTTPException(401, "Wrong username or password.")
    return {"access_token": create_token(user.id), "token_type": "bearer"}


@app.get("/api/expenses", response_model=list[ExpenseOut])
def list_expenses(
    month: Optional[str] = Query(None, pattern=MONTH),
    category: Optional[Category] = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    q = select(Expense).where(Expense.user_id == user.id)
    if month:
        start, end = month_bounds(month)
        q = q.where(Expense.spent_on >= start, Expense.spent_on < end)
    if category:
        q = q.where(Expense.category == category)
    return db.scalars(q.order_by(Expense.spent_on.desc(), Expense.id.desc())).all()


@app.post("/api/expenses", response_model=ExpenseOut, status_code=201)
def create_expense(body: ExpenseIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e = Expense(user_id=user.id, **body.model_dump())
    db.add(e)
    db.commit()
    return e


@app.put("/api/expenses/{expense_id}", response_model=ExpenseOut)
def update_expense(expense_id: int, body: ExpenseIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e = owned(db, user, expense_id)
    for k, v in body.model_dump().items():
        setattr(e, k, v)
    db.commit()
    return e


@app.delete("/api/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, user, expense_id))
    db.commit()


@app.get("/api/summary")
def summary(
    month: Optional[str] = Query(None, pattern=MONTH),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    month = month or date.today().strftime("%Y-%m")
    rows = db.scalars(select(Expense).where(Expense.user_id == user.id)).all()
    totals: dict[str, float] = {}
    for r in rows:
        totals[r.spent_on.strftime("%Y-%m")] = totals.get(r.spent_on.strftime("%Y-%m"), 0) + r.amount
    y, m = int(month[:4]), int(month[5:])
    trend = []
    for i in range(5, -1, -1):
        yy, mm = divmod(y * 12 + (m - 1) - i, 12)
        key = f"{yy:04d}-{mm + 1:02d}"
        trend.append({"month": key, "total": round(totals.get(key, 0), 2)})
    in_month = [r for r in rows if r.spent_on.strftime("%Y-%m") == month]
    by_cat: dict[str, float] = {}
    for r in in_month:
        by_cat[r.category] = by_cat.get(r.category, 0) + r.amount
    return {
        "month": month,
        "total": round(sum(by_cat.values()), 2),
        "count": len(in_month),
        "by_category": sorted(
            ({"category": k, "total": round(v, 2)} for k, v in by_cat.items()), key=lambda d: -d["total"]
        ),
        "trend": trend,
    }


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
