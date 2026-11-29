import os
import smtplib
import ssl

from dotenv import load_dotenv

load_dotenv(".env", override=True)
user = os.getenv("EMAIL_HOST_USER", "").strip()
password = os.getenv("EMAIL_HOST_PASSWORD", "").replace(" ", "")

print("Gmail address:", user.endswith("@gmail.com"))
print("Password length:", len(password))

for port in (587, 465):
    step = "connect"
    try:
        context = ssl.create_default_context()
        if port == 465:
            server = smtplib.SMTP_SSL("smtp.gmail.com", port, timeout=15, context=context)
        else:
            server = smtplib.SMTP("smtp.gmail.com", port, timeout=15)
            step = "secure connection"
            server.starttls(context=context)
        step = "sign in"
        server.login(user, password)
        print(port, "SUCCESS")
        server.quit()
    except Exception as error:
        print(port, "FAILED at", step, "-", type(error).__name__, getattr(error, "smtp_code", ""))