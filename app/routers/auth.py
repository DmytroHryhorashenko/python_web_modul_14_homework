"""Маршрути аутентифікації: реєстрація, JWT, email, пароль, аватар."""

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session

from app import crud
from app.email_pages import (
    password_reset_error_page,
    password_reset_form_page,
    password_reset_success_page,
    verification_error_page,
    verification_success_page,
)
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import (
    EmailRequest,
    LoginRequest,
    PasswordResetConfirm,
    RefreshRequest,
    TokenPair,
    UserCreate,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.cache import clear_cached_user, set_cached_user
from app.services.cloudinary_service import upload_avatar
from app.services.email_service import send_email
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Реєстрація користувача",
)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    existing = crud.get_user_by_email(db, str(user_in.email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Користувач з таким email вже існує",
        )
    user = crud.create_user(db, email=str(user_in.email), password=user_in.password)
    if user.verification_token:
        verification_link = f"{settings.app_base_url}/auth/verify-email?token={user.verification_token}"
        send_email(
            to_email=user.email,
            subject="Verify your email",
            body=f"Open the link to verify your email: {verification_link}",
        )
    return user


@router.post(
    "/login",
    response_model=TokenPair,
    summary="Аутентифікація (отримати access/refresh токени)",
)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = crud.authenticate_user(db, email=str(body.email), password=body.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невірний email або пароль",
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email is not verified",
        )

    access_token = create_access_token(user=user)
    refresh_token = create_refresh_token(user=user)
    crud.set_refresh_token(db, user=user, refresh_token=refresh_token)
    set_cached_user(
        {
            "id": user.id,
            "email": user.email,
            "is_verified": user.is_verified,
            "avatar_url": user.avatar_url,
        }
    )

    return TokenPair(access_token=access_token, refresh_token=refresh_token)


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Оновити пару токенів за refresh_token",
)
def refresh_tokens(body: RefreshRequest, db: Session = Depends(get_db)):
    payload = decode_token(body.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or not crud.verify_refresh_token(db, user=user, refresh_token=body.refresh_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # Rotate refresh token on every refresh
    access_token = create_access_token(user=user)
    refresh_token = create_refresh_token(user=user)
    crud.set_refresh_token(db, user=user, refresh_token=refresh_token)

    return TokenPair(access_token=access_token, refresh_token=refresh_token)


@router.get("/me", response_model=UserResponse, summary="Поточний користувач")
def me(current_user: User = Depends(get_current_user)):
    return current_user


def _verify_email_by_token(db: Session, token: str) -> User | None:
    user = crud.verify_user_email(db, token=token)
    if user:
        clear_cached_user(user.id)
    return user


@router.get(
    "/verify-email",
    summary="Підтвердити email за посиланням з листа (GET)",
    response_class=HTMLResponse,
)
def verify_email_get(token: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    user = _verify_email_by_token(db, token)
    if not user:
        return HTMLResponse(verification_error_page(), status_code=400)
    return HTMLResponse(verification_success_page(user.email))


@router.post(
    "/verify-email",
    response_model=UserResponse,
    summary="Підтвердити email (POST, для API-клієнтів)",
)
def verify_email_post(body: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = _verify_email_by_token(db, body.token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )
    return user


@router.post("/resend-verification", summary="Повторно надіслати email верифікації")
def resend_verification(
    body: EmailRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    user = crud.get_user_by_email(db, str(body.email))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.is_verified:
        return {"message": "Email already verified"}
    if not user.verification_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification token not available")

    verification_link = f"{settings.app_base_url}/auth/verify-email?token={user.verification_token}"
    background_tasks.add_task(
        send_email,
        to_email=user.email,
        subject="Verify your email",
        body=f"Open the link to verify your email: {verification_link}",
    )
    return {"message": "Verification email sent"}


@router.post("/password-reset/request", summary="Запит на скидання паролю")
def request_password_reset(
    body: EmailRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    user = crud.get_user_by_email(db, str(body.email))
    if user:
        token = crud.set_reset_token(db, user)
        reset_link = f"{settings.app_base_url}/auth/password-reset/confirm?token={token}"
        background_tasks.add_task(
            send_email,
            to_email=user.email,
            subject="Password reset",
            body=f"Open the link to reset password: {reset_link}",
        )
    return {"message": "If account exists, reset email has been sent"}


def _reset_password(db: Session, token: str, new_password: str) -> User | None:
    user = crud.reset_password_by_token(db, token=token, new_password=new_password)
    if user:
        clear_cached_user(user.id)
    return user


@router.get(
    "/password-reset/confirm",
    summary="Сторінка встановлення нового пароля за посиланням з листа (GET)",
    response_class=HTMLResponse,
)
def password_reset_confirm_get(token: str = Query(..., min_length=1)):
    action_url = f"{settings.app_base_url}/auth/password-reset/confirm"
    return HTMLResponse(password_reset_form_page(token, action_url))


@router.post("/password-reset/confirm", summary="Підтвердження скидання паролю")
async def confirm_password_reset(request: Request, db: Session = Depends(get_db)):
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        payload = PasswordResetConfirm(**(await request.json()))
        reset_token = payload.token
        password = payload.new_password
        wants_html = False
    else:
        form = await request.form()
        reset_token = form.get("token")
        password = form.get("new_password")
        if not reset_token or not password:
            return HTMLResponse(
                password_reset_error_page("Потрібні поля token та new_password."),
                status_code=400,
            )
        wants_html = True

    user = _reset_password(db, reset_token, password)
    if not user:
        if wants_html:
            return HTMLResponse(
                password_reset_error_page("Недійсний або прострочений токен скидання пароля."),
                status_code=400,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reset token",
        )

    if wants_html:
        return HTMLResponse(password_reset_success_page())

    return JSONResponse({"message": "Password has been reset successfully"})


@router.patch("/avatar", response_model=UserResponse, summary="Оновити аватар через Cloudinary")
def update_avatar(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file_bytes = file.file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file",
        )
    user = db.query(User).filter(User.id == current_user.id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    avatar_url = upload_avatar(file_bytes, file.filename or "avatar", user.id)
    updated_user = crud.set_avatar_url(db, user, avatar_url)
    clear_cached_user(updated_user.id)
    return updated_user

