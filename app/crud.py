"""Репозиторій: операції з користувачами та контактами в базі даних."""

import secrets
from datetime import date

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Contact, User
from app.schemas import ContactCreate, ContactUpdate
from app.security import (
    hash_password,
    hash_refresh_token,
    make_sha256_hash,
    verify_password,
)


def get_user_by_email(db: Session, email: str) -> User | None:
    """Повертає користувача за email або ``None``."""
    return db.query(User).filter(User.email == email).first()


def create_user(db: Session, *, email: str, password: str) -> User:
    """Створює нового користувача з хешованим паролем і токеном верифікації."""
    user = User(
        email=email,
        hashed_password=hash_password(password),
        verification_token=secrets.token_urlsafe(32),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, *, email: str, password: str) -> User | None:
    """Перевіряє email і пароль; повертає користувача або ``None``."""
    user = get_user_by_email(db, email)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def set_refresh_token(db: Session, *, user: User, refresh_token: str | None) -> User:
    """Зберігає хеш refresh-токена для користувача (або очищає його)."""
    user.refresh_token_hash = (
        hash_refresh_token(refresh_token) if refresh_token else None
    )
    db.commit()
    db.refresh(user)
    return user


def verify_refresh_token(db: Session, *, user: User, refresh_token: str) -> bool:
    """Порівнює наданий refresh-токен із збереженим хешем."""
    if not user.refresh_token_hash:
        return False
    return user.refresh_token_hash == hash_refresh_token(refresh_token)


def get_contact(db: Session, *, contact_id: int, user_id: int) -> Contact | None:
    """Повертає контакт за id, якщо він належить користувачу."""
    return (
        db.query(Contact)
        .filter(Contact.id == contact_id, Contact.user_id == user_id)
        .first()
    )


def get_contacts(
    db: Session,
    *,
    user_id: int,
    skip: int = 0,
    limit: int = 100,
    query: str | None = None,
) -> list[Contact]:
    """Список контактів користувача з пагінацією та опційним пошуком."""
    q = db.query(Contact).filter(Contact.user_id == user_id)
    if query:
        pattern = f"%{query}%"
        q = q.filter(
            or_(
                Contact.first_name.ilike(pattern),
                Contact.last_name.ilike(pattern),
                Contact.email.ilike(pattern),
            )
        )
    return q.offset(skip).limit(limit).all()


def _days_until_birthday(birthday: date, today: date) -> int:
    """Кількість днів до наступного дня народження (0 — сьогодні)."""
    this_year = birthday.replace(year=today.year)
    if this_year < today:
        this_year = birthday.replace(year=today.year + 1)
    return (this_year - today).days


def get_upcoming_birthdays(db: Session, *, user_id: int, days: int = 7) -> list[Contact]:
    """Контакти з днями народження протягом наступних ``days`` днів."""
    today = date.today()
    contacts = db.query(Contact).filter(Contact.user_id == user_id).all()
    return [
        contact
        for contact in contacts
        if 0 <= _days_until_birthday(contact.birthday, today) <= days
    ]


def create_contact(db: Session, *, user_id: int, contact_in: ContactCreate) -> Contact:
    """Додає новий контакт для користувача."""
    contact = Contact(user_id=user_id, **contact_in.model_dump())
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def update_contact(
    db: Session, contact: Contact, contact_in: ContactUpdate
) -> Contact:
    """Оновлює поля контакту згідно з переданими даними."""
    update_data = contact_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(contact, field, value)
    db.commit()
    db.refresh(contact)
    return contact


def delete_contact(db: Session, contact: Contact) -> None:
    """Видаляє контакт з бази даних."""
    db.delete(contact)
    db.commit()


def verify_user_email(db: Session, token: str) -> User | None:
    """Підтверджує email за токеном верифікації."""
    user = db.query(User).filter(User.verification_token == token).first()
    if not user:
        return None
    user.is_verified = True
    user.verification_token = None
    db.commit()
    db.refresh(user)
    return user


def set_avatar_url(db: Session, user: User, avatar_url: str) -> User:
    """Зберігає URL аватара користувача."""
    user.avatar_url = avatar_url
    db.commit()
    db.refresh(user)
    return user


def set_reset_token(db: Session, user: User) -> str:
    """Генерує токен скидання паролю та зберігає його хеш."""
    token = secrets.token_urlsafe(32)
    user.reset_token_hash = make_sha256_hash(token)
    db.commit()
    db.refresh(user)
    return token


def reset_password_by_token(db: Session, token: str, new_password: str) -> User | None:
    """Встановлює новий пароль за токеном скидання."""
    token_hash = make_sha256_hash(token)
    user = db.query(User).filter(User.reset_token_hash == token_hash).first()
    if not user:
        return None
    user.hashed_password = hash_password(new_password)
    user.refresh_token_hash = None
    user.reset_token_hash = None
    db.commit()
    db.refresh(user)
    return user
