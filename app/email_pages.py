"""HTML-сторінки для посилань з email (верифікація, скидання пароля)."""

import html


def verification_success_page(email: str) -> str:
    """Сторінка успішного підтвердження email."""
    safe_email = html.escape(email)
    return f"""<!DOCTYPE html>
<html lang="uk">
<head><meta charset="UTF-8"><title>Email підтверджено</title></head>
<body>
  <h1>Email успішно підтверджено</h1>
  <p>Обліковий запис <strong>{safe_email}</strong> активовано. Тепер можна увійти в застосунок.</p>
</body>
</html>"""


def verification_error_page() -> str:
    """Сторінка помилки верифікації."""
    return """<!DOCTYPE html>
<html lang="uk">
<head><meta charset="UTF-8"><title>Помилка верифікації</title></head>
<body>
  <h1>Недійсне посилання</h1>
  <p>Токен верифікації недійсний або вже використаний.</p>
</body>
</html>"""


def password_reset_form_page(token: str, action_url: str) -> str:
    """Форма встановлення нового пароля."""
    safe_token = html.escape(token, quote=True)
    safe_url = html.escape(action_url, quote=True)
    return f"""<!DOCTYPE html>
<html lang="uk">
<head><meta charset="UTF-8"><title>Новий пароль</title></head>
<body>
  <h1>Встановити новий пароль</h1>
  <form method="post" action="{safe_url}">
    <input type="hidden" name="token" value="{safe_token}">
    <label>Новий пароль: <input type="password" name="new_password" minlength="6" required></label>
    <button type="submit">Зберегти пароль</button>
  </form>
</body>
</html>"""


def password_reset_success_page() -> str:
    """Сторінка успішної зміни пароля."""
    return """<!DOCTYPE html>
<html lang="uk">
<head><meta charset="UTF-8"><title>Пароль оновлено</title></head>
<body>
  <h1>Пароль успішно змінено</h1>
  <p>Тепер можна увійти з новим паролем.</p>
</body>
</html>"""


def password_reset_error_page(message: str) -> str:
    """Сторінка помилки скидання пароля."""
    safe_message = html.escape(message)
    return f"""<!DOCTYPE html>
<html lang="uk">
<head><meta charset="UTF-8"><title>Помилка</title></head>
<body>
  <h1>Не вдалося змінити пароль</h1>
  <p>{safe_message}</p>
</body>
</html>"""
