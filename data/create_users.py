import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, User
import hashlib

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def create_users():
    db = SessionLocal()
    users = [
        {"username": "admin", "password": "admin", "role": "admin"},
        {"username": "manager", "password": "manager", "role": "manager"},
        {"username": "cashier", "password": "cashier", "role": "cashier"},
    ]
    for u in users:
        hashed = hash_password(u["password"])
        user = User(username=u["username"], hashed_password=hashed, role=u["role"])
        db.add(user)
    db.commit()
    print("Пользователи созданы: admin, manager, cashier (пароль совпадает с именем)")

if __name__ == "__main__":
    create_users()