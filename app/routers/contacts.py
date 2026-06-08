"""Маршрути CRUD для контактів (потрібна авторизація)."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.limiter import limiter
from app.models import User
from app.schemas import ContactCreate, ContactResponse, ContactUpdate
from app.security import get_current_user

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.post(
    "/",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Створити новий контакт",
)
@limiter.limit("5/minute")
def create_contact(
    request: Request,
    contact_in: ContactCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return crud.create_contact(db, user_id=current_user.id, contact_in=contact_in)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Контакт з таким email вже існує",
        )


@router.get(
    "/",
    response_model=list[ContactResponse],
    summary="Отримати список контактів",
)
@limiter.limit("60/minute")
def list_contacts(
    request: Request,
    skip: int = Query(0, ge=0, description="Кількість записів для пропуску"),
    limit: int = Query(100, ge=1, le=500, description="Максимум записів"),
    q: str | None = Query(
        None,
        description="Пошук за ім'ям, прізвищем або email",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud.get_contacts(
        db, user_id=current_user.id, skip=skip, limit=limit, query=q
    )


@router.get(
    "/birthdays/upcoming",
    response_model=list[ContactResponse],
    summary="Контакти з днями народження на найближчі 7 днів",
)
@limiter.limit("30/minute")
def upcoming_birthdays(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud.get_upcoming_birthdays(db, user_id=current_user.id, days=7)


@router.get(
    "/{contact_id}",
    response_model=ContactResponse,
    summary="Отримати контакт за ідентифікатором",
)
@limiter.limit("60/minute")
def get_contact(
    request: Request,
    contact_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contact = crud.get_contact(db, contact_id=contact_id, user_id=current_user.id)
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Контакт не знайдено",
        )
    return contact


@router.put(
    "/{contact_id}",
    response_model=ContactResponse,
    summary="Оновити контакт",
)
@limiter.limit("20/minute")
def update_contact(
    request: Request,
    contact_id: int,
    contact_in: ContactUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contact = crud.get_contact(db, contact_id=contact_id, user_id=current_user.id)
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Контакт не знайдено",
        )
    try:
        return crud.update_contact(db, contact, contact_in)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Контакт з таким email вже існує",
        )


@router.delete(
    "/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити контакт",
)
@limiter.limit("20/minute")
def delete_contact(
    request: Request,
    contact_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contact = crud.get_contact(db, contact_id=contact_id, user_id=current_user.id)
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Контакт не знайдено",
        )
    crud.delete_contact(db, contact)
