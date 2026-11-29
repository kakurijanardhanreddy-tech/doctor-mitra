"""Creates the private .env settings file. Run once: python create_env.py"""
import secrets
from getpass import getpass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
env_file = BASE_DIR / ".env"

if env_file.exists():
    raise SystemExit(".env already exists. Open it in VS Code if you want to change it.")

print("Type the password you chose for the MySQL user 'hospital_user'.")
print("(Nothing appears while you type. This is normal.)")
password = getpass("Password: ")
if not password or "'" in password:
    raise SystemExit("The password cannot be empty or contain a ' character. Run again.")

text = (BASE_DIR / ".env.example").read_text(encoding="utf-8")
text = text.replace("replace-me", secrets.token_urlsafe(50))
text = text.replace("your-mysql-password", f"'{password}'")
env_file.write_text(text, encoding="utf-8")
print("Done. The .env file was created.")
