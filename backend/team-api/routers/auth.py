import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Optional
import pymysql
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
import config

router = APIRouter(prefix="/api/auth", tags=["5. 회원 인증 (회원가입 · 로그인 · 내 정보)"])

TOKEN_SECRET = os.environ.get("TOKEN_SECRET", "").encode("utf-8")  # 팀 API 컨테이너끼리 같은 값이어야 한다
if len(TOKEN_SECRET) < 16:
    raise RuntimeError("TOKEN_SECRET 이 비어 있거나 너무 짧습니다 (.env 확인)")
TOKEN_EXPIRE_SEC = 86400 * 7

def ensure_users_table():
    conn = pymysql.connect(**config.MARIADB_MASTER, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INT AUTO_INCREMENT PRIMARY KEY,
                    email VARCHAR(120) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    nickname VARCHAR(50) NOT NULL,
                    age_group VARCHAR(10) DEFAULT '20',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
    finally:
        conn.close()

def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"

def _verify_password(password: str, stored: str) -> bool:
    try:
        salt, hex_hash = stored.split("$", 1)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return hmac.compare_digest(dk.hex(), hex_hash)
    except Exception:
        return False

def _create_token(payload: dict) -> str:
    data = {**payload, "exp": int(time.time()) + TOKEN_EXPIRE_SEC}
    raw = base64.urlsafe_b64encode(json.dumps(data, ensure_ascii=False).encode("utf-8")).decode("utf-8")
    sig = hmac.new(TOKEN_SECRET, raw.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"

def decode_token(token: str) -> dict:
    try:
        raw, sig = token.split(".", 1)
        expected = hmac.new(TOKEN_SECRET, raw.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise ValueError("Invalid signature")
        data = json.loads(base64.urlsafe_b64decode(raw.encode("utf-8")).decode("utf-8"))
        if data.get("exp", 0) < int(time.time()):
            raise ValueError("Token expired")
        return data
    except Exception:
        raise HTTPException(status_code=401, detail="유효하지 않거나 만료된 로그인 토큰입니다.")

def get_current_user(authorization: Optional[str]) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    return decode_token(authorization.split(" ", 1)[1].strip())

class SignupRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=120)
    password: str = Field(..., min_length=4, max_length=100)
    nickname: str = Field(..., min_length=1, max_length=50)
    age_group: Optional[str] = "20"

class LoginRequest(BaseModel):
    email: str
    password: str

@router.post("/signup")
def signup(req: SignupRequest):
    """회원가입"""
    email = req.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="올바른 이메일 형식이 아닙니다.")
    ensure_users_table()
    conn = pymysql.connect(**config.MARIADB_MASTER, cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT user_id FROM users WHERE email = %s", (email,))
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="이미 가입된 이메일입니다.")
            cur.execute(
                "INSERT INTO users (email, password_hash, nickname, age_group) VALUES (%s, %s, %s, %s)",
                (email, _hash_password(req.password), req.nickname.strip(), req.age_group or "20"),
            )
            uid = cur.lastrowid
            cur.execute("SELECT created_at FROM users WHERE user_id = %s", (uid,))
            row = cur.fetchone()
            cdate = row["created_at"].strftime("%Y-%m-%d") if row else ""
        uinfo = {
            "user_id": uid,
            "login_id": email.split("@")[0],
            "email": email,
            "nickname": req.nickname.strip(),
            "age_group": req.age_group or "20",
            "created_at": cdate,
        }
        return {"status": "ok", "access_token": _create_token(uinfo), "token_type": "bearer", "user": uinfo}
    finally:
        conn.close()

@router.post("/login")
def login(req: LoginRequest):
    """로그인 (JWT 토큰 발급)"""
    email = req.email.strip().lower()
    ensure_users_table()
    conn = pymysql.connect(**config.MARIADB_MASTER, cursorclass=pymysql.cursors.DictCursor)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email = %s", (email,))
            row = cur.fetchone()
        if not row or not _verify_password(req.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다.")
        cdate = row["created_at"].strftime("%Y-%m-%d") if row.get("created_at") else ""
        uinfo = {
            "user_id": row["user_id"],
            "login_id": row["email"].split("@")[0],
            "email": row["email"],
            "nickname": row["nickname"],
            "age_group": row["age_group"],
            "created_at": cdate,
        }
        return {"status": "ok", "access_token": _create_token(uinfo), "token_type": "bearer", "user": uinfo}
    finally:
        conn.close()

@router.get("/me")
def get_me(authorization: Optional[str] = Header(None)):
    """내 회원 정보 조회 (마이페이지 기본 정보)"""
    data = get_current_user(authorization)
    return {
        "status": "ok",
        "user": {
            "user_id": data["user_id"],
            "login_id": data.get("login_id", data["email"].split("@")[0]),
            "email": data["email"],
            "nickname": data["nickname"],
            "age_group": data.get("age_group", "20"),
            "created_at": data.get("created_at", ""),
        },
    }
