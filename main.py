import os
import time
from datetime import datetime, timezone, timedelta

import httpx
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from pydantic import BaseModel, HttpUrl, Field
from pwdlib import PasswordHash

from database import SessionLocal, engine, Base
from models import MonitorHistory, Incident, MonitorTarget, User


# Database
Base.metadata.create_all(bind=engine)

# Application
app = FastAPI(
    title="FaultLens",
    description="API Reliability and Incident Management Platform",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Authentication configuration
# Development fallback only; set FAULTLENS_SECRET_KEY in the environment
# before deployment and keep the real key private.
SECRET_KEY = os.getenv(
    "FAULTLENS_SECRET_KEY",
    "development-only-change-this-secret-before-deployment",
)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
password_hash = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(data: dict) -> str:
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = jwt.decode(
            credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM]
        )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token.")
        user_id = int(user_id)
    except (JWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active:
            raise HTTPException(
                status_code=401, detail="User not found or inactive."
            )
        return user
    finally:
        db.close()


# Request models
class MonitorRequest(BaseModel):
    url: HttpUrl


class TargetRequest(BaseModel):
    url: HttpUrl
    interval_seconds: int = Field(default=60, ge=30, le=3600)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


# Scheduler
scheduler = BackgroundScheduler(timezone="UTC")


def run_scheduled_monitoring(target_id: int):
    db = SessionLocal()
    try:
        target = (
            db.query(MonitorTarget)
            .filter(
                MonitorTarget.id == target_id,
                MonitorTarget.enabled.is_(True),
            )
            .first()
        )
        if target:
            print(f"Automatic monitoring: {target.url}")
            monitor_api(MonitorRequest(url=target.url))
    except Exception as exc:
        print(f"Scheduled monitoring failed: {exc}")
    finally:
        db.close()


def schedule_target(target):
    scheduler.add_job(
        run_scheduled_monitoring,
        trigger="interval",
        seconds=target.interval_seconds,
        args=[target.id],
        id=f"target_{target.id}",
        replace_existing=True,
        next_run_time=datetime.now(timezone.utc),
    )


@app.on_event("startup")
def start_scheduler():
    db = SessionLocal()
    try:
        targets = (
            db.query(MonitorTarget)
            .filter(MonitorTarget.enabled.is_(True))
            .all()
        )
        for target in targets:
            schedule_target(target)
        if not scheduler.running:
            scheduler.start()
        print("FaultLens automatic monitoring started!")
    finally:
        db.close()


@app.on_event("shutdown")
def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        print("FaultLens scheduler stopped.")


# Home and basic endpoints
@app.get("/")
def home():
    return FileResponse("templates/dashboard.html")


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/about")
def about():
    return {
        "project": "FaultLens",
        "purpose": "Monitor APIs and detect failures",
        "features": [
            "API health monitoring",
            "Response time tracking",
            "Incident management",
            "Monitoring history",
            "Uptime statistics",
            "User registration and login",
        ],
    }


# Register, login and authenticated profile
@app.post("/register", status_code=201)
def register_user(request: RegisterRequest):
    db = SessionLocal()
    try:
        full_name = request.full_name.strip()
        email = request.email.strip().lower()
        if not full_name:
            raise HTTPException(status_code=422, detail="Full name is required.")
        if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            raise HTTPException(status_code=422, detail="Enter a valid email.")

        existing_user = db.query(User).filter(User.email == email).first()
        if existing_user:
            raise HTTPException(
                status_code=409, detail="Email is already registered."
            )

        user = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(request.password),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return {
            "message": "Registration successful!",
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Registration failed.")
    finally:
        db.close()


@app.post("/login")
def login_user(request: LoginRequest):
    db = SessionLocal()
    try:
        email = request.email.strip().lower()
        user = db.query(User).filter(User.email == email).first()

        if not user or not verify_password(
            request.password, user.hashed_password
        ):
            raise HTTPException(
                status_code=401, detail="Invalid email or password."
            )
        if not user.is_active:
            raise HTTPException(status_code=403, detail="Account is inactive.")

        token = create_access_token({"sub": str(user.id)})
        return {
            "message": "Login successful!",
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
            },
        }
    finally:
        db.close()


@app.get("/me")
def get_my_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "is_active": current_user.is_active,
        "created_at": (
            current_user.created_at.isoformat()
            if current_user.created_at
            else None
        ),
    }


# URL validation
def validate_public_url(url: HttpUrl):
    hostname = url.host.lower()
    if (
        hostname in {"localhost", "127.0.0.1", "::1"}
        or hostname.endswith(".localhost")
        or hostname.endswith(".local")
    ):
        raise HTTPException(
            status_code=400, detail="Local URLs cannot be monitored."
        )


# Manual API monitoring
@app.post("/monitor")
def monitor_api(request: MonitorRequest):
    validate_public_url(request.url)
    url = str(request.url)
    db = SessionLocal()
    start_time = time.perf_counter()

    try:
        try:
            with httpx.Client(
                timeout=5.0,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                response = client.get(url)

            result = {
                "url": url,
                "status_code": response.status_code,
                "status": (
                    "UP" if 200 <= response.status_code < 400 else "DOWN"
                ),
                "response_time_ms": round(
                    (time.perf_counter() - start_time) * 1000, 2
                ),
                "error": None,
                "checked_at": datetime.now(timezone.utc),
            }
        except httpx.TimeoutException:
            result = {
                "url": url,
                "status_code": None,
                "status": "DOWN",
                "response_time_ms": round(
                    (time.perf_counter() - start_time) * 1000, 2
                ),
                "error": "Request timed out after 5 seconds",
                "checked_at": datetime.now(timezone.utc),
            }
        except httpx.RequestError:
            result = {
                "url": url,
                "status_code": None,
                "status": "DOWN",
                "response_time_ms": round(
                    (time.perf_counter() - start_time) * 1000, 2
                ),
                "error": "Could not connect to the API",
                "checked_at": datetime.now(timezone.utc),
            }

        record = MonitorHistory(**result)
        db.add(record)

        open_incident = (
            db.query(Incident)
            .filter(Incident.url == url, Incident.status == "OPEN")
            .first()
        )
        incident_status = None

        if result["status"] == "DOWN":
            if open_incident is None:
                db.add(
                    Incident(
                        url=url,
                        status="OPEN",
                        error_message=(
                            result["error"]
                            or f"HTTP status {result['status_code']}"
                        ),
                    )
                )
            incident_status = "OPEN"
        elif result["status"] == "UP" and open_incident:
            open_incident.status = "RESOLVED"
            open_incident.resolved_at = datetime.now(timezone.utc)
            incident_status = "RESOLVED"

        db.commit()
        db.refresh(record)
        return {
            "url": record.url,
            "status_code": record.status_code,
            "status": record.status,
            "response_time_ms": record.response_time_ms,
            "error": record.error,
            "checked_at": (
                record.checked_at.isoformat() if record.checked_at else None
            ),
            "history_id": record.id,
            "incident_status": incident_status,
            "message": "Monitoring result saved successfully",
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=(
                "Monitoring result could not be saved. "
                "Check the server terminal for details."
            ),
        )
    finally:
        db.close()


# Monitoring history
@app.get("/history")
def get_monitoring_history():
    db = SessionLocal()
    try:
        records = (
            db.query(MonitorHistory)
            .order_by(MonitorHistory.id.desc())
            .limit(100)
            .all()
        )
        return {
            "total_records": len(records),
            "history": [
                {
                    "id": row.id,
                    "url": row.url,
                    "status_code": row.status_code,
                    "status": row.status,
                    "response_time_ms": row.response_time_ms,
                    "error": row.error,
                    "checked_at": (
                        row.checked_at.isoformat() if row.checked_at else None
                    ),
                }
                for row in records
            ],
        }
    finally:
        db.close()


# Statistics
@app.get("/stats")
def get_monitoring_stats():
    db = SessionLocal()
    try:
        total_checks = db.query(MonitorHistory).count()
        up_checks = (
            db.query(MonitorHistory)
            .filter(MonitorHistory.status == "UP")
            .count()
        )
        down_checks = (
            db.query(MonitorHistory)
            .filter(MonitorHistory.status == "DOWN")
            .count()
        )
        availability = (
            round((up_checks / total_checks) * 100, 2)
            if total_checks
            else 0.0
        )
        return {
            "total_checks": total_checks,
            "up_checks": up_checks,
            "down_checks": down_checks,
            "availability_percentage": availability,
        }
    finally:
        db.close()


# Incidents
@app.get("/incidents")
def get_incidents():
    db = SessionLocal()
    try:
        records = (
            db.query(Incident)
            .order_by(Incident.id.desc())
            .limit(100)
            .all()
        )
        return {
            "total_incidents": len(records),
            "incidents": [
                {
                    "id": row.id,
                    "url": row.url,
                    "status": row.status,
                    "error_message": row.error_message,
                    "created_at": (
                        row.created_at.isoformat() if row.created_at else None
                    ),
                    "resolved_at": (
                        row.resolved_at.isoformat() if row.resolved_at else None
                    ),
                }
                for row in records
            ],
        }
    finally:
        db.close()


# Monitoring targets
@app.post("/targets")
def register_target(request: TargetRequest):
    validate_public_url(request.url)
    url = str(request.url)
    db = SessionLocal()
    try:
        existing = db.query(MonitorTarget).filter(
            MonitorTarget.url == url
        ).first()
        if existing:
            raise HTTPException(
                status_code=409, detail="This API is already registered."
            )

        target = MonitorTarget(
            url=url,
            interval_seconds=request.interval_seconds,
            enabled=True,
        )
        db.add(target)
        db.commit()
        db.refresh(target)

        if scheduler.running:
            schedule_target(target)

        return {
            "message": "API registered successfully",
            "target_id": target.id,
            "url": target.url,
            "interval_seconds": target.interval_seconds,
            "enabled": target.enabled,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500, detail="Could not register API."
        )
    finally:
        db.close()


@app.get("/targets")
def get_targets():
    db = SessionLocal()
    try:
        targets = (
            db.query(MonitorTarget)
            .order_by(MonitorTarget.id.desc())
            .all()
        )
        return {
            "total_targets": len(targets),
            "targets": [
                {
                    "id": row.id,
                    "url": row.url,
                    "enabled": row.enabled,
                    "interval_seconds": row.interval_seconds,
                    "created_at": (
                        row.created_at.isoformat() if row.created_at else None
                    ),
                }
                for row in targets
            ],
        }
    finally:
        db.close()
