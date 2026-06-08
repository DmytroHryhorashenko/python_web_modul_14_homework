"""Модульні тести репозиторію (app.crud) на базі unittest."""

import unittest
from datetime import date, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import crud
from app.database import Base
from app.schemas import ContactCreate, ContactUpdate


class TestCrudRepository(unittest.TestCase):
    """Тести CRUD-операцій з користувачами та контактами."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(cls.engine)
        cls.Session = sessionmaker(bind=cls.engine)

    @classmethod
    def tearDownClass(cls) -> None:
        Base.metadata.drop_all(cls.engine)
        cls.engine.dispose()

    def setUp(self) -> None:
        self.db = self.Session()
        for table in reversed(Base.metadata.sorted_tables):
            self.db.execute(table.delete())
        self.db.commit()
        self.user = crud.create_user(
            self.db, email="repo@test.com", password="password1"
        )
        self.user.is_verified = True
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()

    def _contact_payload(self, **overrides) -> ContactCreate:
        data = {
            "first_name": "Іван",
            "last_name": "Петренко",
            "email": "ivan@example.com",
            "phone": "+380501234567",
            "birthday": date(1990, 5, 15),
            "additional_data": "note",
        }
        data.update(overrides)
        return ContactCreate(**data)

    def test_get_user_by_email_found_and_missing(self) -> None:
        found = crud.get_user_by_email(self.db, "repo@test.com")
        self.assertIsNotNone(found)
        self.assertEqual(found.email, "repo@test.com")
        self.assertIsNone(crud.get_user_by_email(self.db, "missing@test.com"))

    def test_authenticate_user(self) -> None:
        self.assertIsNotNone(
            crud.authenticate_user(
                self.db, email="repo@test.com", password="password1"
            )
        )
        self.assertIsNone(
            crud.authenticate_user(
                self.db, email="repo@test.com", password="wrong"
            )
        )

    def test_refresh_token_flow(self) -> None:
        crud.set_refresh_token(self.db, user=self.user, refresh_token="refresh-abc")
        self.assertTrue(
            crud.verify_refresh_token(self.db, user=self.user, refresh_token="refresh-abc")
        )
        self.assertFalse(
            crud.verify_refresh_token(self.db, user=self.user, refresh_token="bad")
        )
        crud.set_refresh_token(self.db, user=self.user, refresh_token=None)
        self.assertFalse(
            crud.verify_refresh_token(self.db, user=self.user, refresh_token="refresh-abc")
        )

    def test_contact_crud_and_search(self) -> None:
        created = crud.create_contact(
            self.db, user_id=self.user.id, contact_in=self._contact_payload()
        )
        fetched = crud.get_contact(
            self.db, contact_id=created.id, user_id=self.user.id
        )
        self.assertIsNotNone(fetched)
        self.assertEqual(len(crud.get_contacts(self.db, user_id=self.user.id)), 1)
        self.assertEqual(
            len(crud.get_contacts(self.db, user_id=self.user.id, query="Петренко")),
            1,
        )
        updated = crud.update_contact(
            self.db, created, ContactUpdate(first_name="Олег")
        )
        self.assertEqual(updated.first_name, "Олег")
        crud.delete_contact(self.db, created)
        self.assertIsNone(
            crud.get_contact(self.db, contact_id=created.id, user_id=self.user.id)
        )

    def test_upcoming_birthday_rolls_to_next_year(self) -> None:
        today = date.today()
        past_this_year = today - timedelta(days=10)
        crud.create_contact(
            self.db,
            user_id=self.user.id,
            contact_in=self._contact_payload(
                email="rolled@example.com",
                birthday=past_this_year.replace(year=1988),
            ),
        )
        upcoming = crud.get_upcoming_birthdays(self.db, user_id=self.user.id, days=400)
        self.assertIn("rolled@example.com", {c.email for c in upcoming})

    def test_upcoming_birthdays(self) -> None:
        today = date.today()
        soon = today + timedelta(days=3)
        later = today + timedelta(days=30)
        crud.create_contact(
            self.db,
            user_id=self.user.id,
            contact_in=self._contact_payload(
                email="soon@example.com",
                birthday=soon.replace(year=1990),
            ),
        )
        crud.create_contact(
            self.db,
            user_id=self.user.id,
            contact_in=self._contact_payload(
                email="later@example.com",
                birthday=later.replace(year=1985),
            ),
        )
        upcoming = crud.get_upcoming_birthdays(self.db, user_id=self.user.id, days=7)
        emails = {c.email for c in upcoming}
        self.assertIn("soon@example.com", emails)
        self.assertNotIn("later@example.com", emails)

    def test_verify_user_email(self) -> None:
        token = self.user.verification_token
        verified = crud.verify_user_email(self.db, token)
        self.assertTrue(verified.is_verified)
        self.assertIsNone(crud.verify_user_email(self.db, token))

    def test_password_reset_and_avatar(self) -> None:
        reset_token = crud.set_reset_token(self.db, self.user)
        updated = crud.reset_password_by_token(
            self.db, token=reset_token, new_password="newpass99"
        )
        self.assertIsNotNone(updated)
        self.assertTrue(
            crud.authenticate_user(
                self.db, email="repo@test.com", password="newpass99"
            )
        )
        with_avatar = crud.set_avatar_url(
            self.db, self.user, "https://cdn.test/avatar.png"
        )
        self.assertEqual(with_avatar.avatar_url, "https://cdn.test/avatar.png")


if __name__ == "__main__":
    unittest.main()
