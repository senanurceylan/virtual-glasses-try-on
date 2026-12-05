"""Admin hesabı oluşturur ya da mevcut bir hesabı admin yapar (yalnızca sunucuya erişimi olan kişi kullanabilir).

Kayıt formu her zaman 'user' rolü verir; admin rolü bilinçli olarak yalnızca bu komutla atanır.
Parola komut satırı argümanı olarak ALINMAZ (kabuk geçmişine düşmesin); gizli olarak iki kez sorulur.

Kullanım (backend klasöründen):
    .venv/bin/python -m app.create_admin --email admin@ornek.com --name "Yönetici"
    .venv/bin/python -m app.create_admin --email kayitli@ornek.com --promote      # mevcut hesabı admin yap
"""

import argparse
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import User
from app.passwords import hash_password
from app.schemas import PASSWORD_MAX, PASSWORD_MIN, RegisterRequest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Admin hesabı oluştur")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Yönetici")
    parser.add_argument("--promote", action="store_true", help="Var olan hesabı admin yap (parola değişmez)")
    args = parser.parse_args(argv)

    with Session(get_engine()) as db:
        email = args.email.strip().lower()
        user = db.scalar(select(User).where(User.email == email))
        if args.promote:
            if user is None:
                print("Bu e-postayla hesap yok.", file=sys.stderr)
                return 1
            user.role, user.is_active = "admin", True
            db.commit()
            print(f"{email} artık admin.")
            return 0
        if user is not None:
            print("Bu e-postayla zaten bir hesap var. Admin yapmak için --promote kullanın.", file=sys.stderr)
            return 1
        password = getpass.getpass(f"Parola ({PASSWORD_MIN}–{PASSWORD_MAX} karakter): ")
        if password != getpass.getpass("Parola (tekrar): "):
            print("Parolalar eşleşmiyor.", file=sys.stderr)
            return 1
        try:
            data = RegisterRequest(email=email, password=password, display_name=args.name)  # aynı doğrulama kuralları
        except ValidationError as exc:
            for err in exc.errors():
                print(f"Geçersiz {err['loc'][0]}: {err['msg']}", file=sys.stderr)
            return 1
        db.add(User(email=data.email, display_name=data.display_name, password_hash=hash_password(data.password), role="admin"))
        db.commit()
        print(f"Admin oluşturuldu: {data.email}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
