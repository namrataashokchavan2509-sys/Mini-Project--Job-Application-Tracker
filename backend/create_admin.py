
from app import app, db, bcrypt
from models import User

with app.app_context():
    email = input("Enter admin email: ").strip().lower()
    name = input("Enter admin name: ").strip()
    password = input("Enter admin password: ")

    existing_user = User.query.filter_by(email=email).first()

    if existing_user:
        print("An account with this email already exists.")
    else:
        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        admin = User(
            name=name,
            email=email,
            password_hash=hashed_password,
            role="admin"
        )

        db.session.add(admin)
        db.session.commit()

        print("Admin account created successfully!")
