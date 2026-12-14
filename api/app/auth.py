"""로그인: 이메일, 세션 토큰, 개발용 소셜 로그인. 실제 카카오·네이버·구글 로그인은 oauth.py, 가입은 signup.py.

회원은 가입 화면을 끝까지 낸 사람만이다 (users.terms_agreed_at). 소셜 로그인으로 처음 온 사람은
회원을 만들지 않고 가입 대기표(signup_tickets)만 준다 → 웹앱이 "새로 가입할까요?"를 묻고 가입 화면으로 보낸다.

개발용 소셜 로그인(/auth/dev/...)은 키를 받기 전에 화면을 시험하는 용도. 운영에서는 DEV_LOGIN=0 으로 끈다.
"""

import os
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import get_db
from .models import AuthIdentity, LoginSession, SignupTicket, User, utcnow
from .security import new_token, token_hash, verify_password

SESSION_DAYS = 30
SIGNUP_MINUTES = 30
DEV_LOGIN = os.getenv("DEV_LOGIN", "1") == "1"

router = APIRouter(prefix="/auth", tags=["auth"])


# ---------- dependencies ----------
def _bearer(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def optional_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User | None:
    token = _bearer(authorization)
    if not token:
        return None
    s = db.get(LoginSession, token_hash(token))
    if not s or aware(s.expires_at) < utcnow():
        return None
    user = db.get(User, s.user_id)
    return user if user and user.terms_agreed_at else None    # 가입을 안 끝낸 계정은 로그인으로 치지 않는다


def current_user(user: User | None = Depends(optional_user)) -> User:
    if not user:
        raise HTTPException(401, "로그인이 필요합니다")
    return user


# ---------- helpers ----------
def aware(t):
    """SQLite 는 시간대를 버리고 돌려준다 → UTC 로 본다."""
    return t if t.tzinfo else t.replace(tzinfo=utcnow().tzinfo)


def issue_session(db: Session, user: User) -> str:
    token = new_token()
    db.add(LoginSession(token_hash=token_hash(token), user_id=user.id, expires_at=utcnow() + timedelta(days=SESSION_DAYS)))
    db.commit()
    return token


def _date(v):
    try:
        return date.fromisoformat(v) if v else None
    except ValueError:
        return None


def start_signup(db: Session, provider: str, provider_user_id: str, info: dict, next_path: str = "/") -> str:
    """처음 온 소셜 계정: 회원은 만들지 않고 30분짜리 가입 대기표를 준다."""
    db.execute(delete(SignupTicket).where(SignupTicket.expires_at < utcnow()))
    db.execute(delete(SignupTicket).where(SignupTicket.provider == provider,
                                          SignupTicket.provider_user_id == provider_user_id))
    ticket = new_token()
    name, email, sex, nick = info.get("name"), info.get("email"), info.get("sex"), info.get("nickname")
    db.add(SignupTicket(token_hash=token_hash(ticket), provider=provider, provider_user_id=provider_user_id,
                        name=(name or None) and name[:50], nickname=(nick or None) and nick[:20], email=(email or None) and email.lower()[:255],
                        sex=sex if sex in ("female", "male") else None, birth_date=_date(info.get("birth")),
                        next_path=next_path,
                        expires_at=utcnow() + timedelta(minutes=SIGNUP_MINUTES)))
    db.commit()
    return ticket


def social_login(db: Session, provider: str, provider_user_id: str, info: dict, next_path: str = "/") -> "TokenOut":
    """가입한 회원이면 로그인, 처음이면 가입 대기표."""
    ident = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == provider,
                                                 AuthIdentity.provider_user_id == provider_user_id))
    if ident and ident.user.terms_agreed_at:
        ident.last_login_at = utcnow()
        u = ident.user                    # 2. 연결된 회원: 비어 있는 칸만 채운다 (회원이 고친 값은 그대로)
        u.email = u.email or (info.get("email") or None)
        u.sex = u.sex or (info.get("sex") if info.get("sex") in ("female", "male") else None)
        u.birth_date = u.birth_date or _date(info.get("birth"))
        return TokenOut(token=issue_session(db, u), user_id=ident.user_id, is_new=False)
    if ident:            # 예전 방식으로 만들어진, 가입 정보를 안 낸 계정 → 지우고 가입부터 다시
        db.delete(ident.user)
        db.flush()
    return TokenOut(signup_ticket=start_signup(db, provider, provider_user_id, info, next_path),
                    provider=provider, is_new=True)


class TokenOut(BaseModel):
    """로그인됐으면 token, 처음 온 소셜 계정이면 signup_ticket (가입 화면을 내야 회원이 된다)."""
    token: str | None = None
    user_id: str | None = None
    is_new: bool = False
    signup_ticket: str | None = None
    provider: str | None = None


class EmailLogin(BaseModel):
    email: EmailStr
    password: str


class DevSocial(BaseModel):
    provider_user_id: str = Field(min_length=1, max_length=255)
    name: str | None = None
    nickname: str | None = None
    email: str | None = None                # 개발용: 서비스가 주는 값을 흉내
    sex: str | None = None
    birth: str | None = None
    model_user_id: str | None = None        # 개발용: 학습 데이터 사용자로 보기 (예: demo_d3)


# ---------- routes ----------
@router.post("/email/login", response_model=TokenOut)
def email_login(body: EmailLogin, db: Session = Depends(get_db)):
    ident = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == "email",
                                                 AuthIdentity.provider_user_id == body.email.lower()))
    if not ident or not verify_password(body.password, ident.password_hash):
        raise HTTPException(401, "이메일 또는 비밀번호가 맞지 않습니다")
    if not ident.user.terms_agreed_at:
        raise HTTPException(403, "가입을 마치지 않은 계정이에요. 회원가입을 다시 해 주세요")
    ident.last_login_at = utcnow()
    return TokenOut(token=issue_session(db, ident.user), user_id=ident.user_id, is_new=False)


@router.post("/dev/{provider}", response_model=TokenOut)
def dev_social_login(provider: str, body: DevSocial, db: Session = Depends(get_db)):
    """개발용 소셜 로그인 (OAuth 없이 provider_user_id 로 바로). 운영에서는 DEV_LOGIN=0."""
    if not DEV_LOGIN:
        raise HTTPException(404, "not found")
    if provider not in ("kakao", "naver", "google"):
        raise HTTPException(400, "kakao, naver, google 중 하나")
    if body.model_user_id:     # 데모 회원: 가입 화면 없이 바로 (학습 데이터의 사용자로 보기)
        ident = db.scalar(select(AuthIdentity).where(AuthIdentity.provider == provider,
                                                     AuthIdentity.provider_user_id == body.provider_user_id))
        user = ident.user if ident else User(name=body.name)
        if not ident:
            db.add(user)
            db.flush()
            db.add(AuthIdentity(user_id=user.id, provider=provider, provider_user_id=body.provider_user_id))
        user.model_user_id, user.terms_agreed_at = body.model_user_id, user.terms_agreed_at or utcnow()
        return TokenOut(token=issue_session(db, user), user_id=user.id)
    return social_login(db, provider, body.provider_user_id,
                        dict(name=body.name, nickname=body.nickname, email=body.email, sex=body.sex, birth=body.birth))


@router.post("/logout", status_code=204)
def logout(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    token = _bearer(authorization)
    if token and (s := db.get(LoginSession, token_hash(token))):
        db.delete(s)
        db.commit()
