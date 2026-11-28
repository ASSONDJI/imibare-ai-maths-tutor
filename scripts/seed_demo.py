"""Create demo accounts with random passwords (printed ONCE). For the demo and the 3-person usability test.
python scripts/seed_demo.py            # admin, teacher, and 3 learners"""
import secrets, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from app import db, security

ACCOUNTS = [("admin", "admin", "Administrator"), ("teacher1", "teacher", "Teacher demo"),
            ("learner1", "student", "Learner 1"), ("learner2", "student", "Learner 2"), ("learner3", "student", "Learner 3")]
print(f"{'username':<10} {'role':<8} password")
for username, role, name in ACCOUNTS:
    if db.get_user_by_name(username):
        print(f"{username:<10} {role:<8} (exists already, unchanged)"); continue
    pw = secrets.token_urlsafe(9)
    db.create_user(username, name, role, security.hash_password(pw))
    print(f"{username:<10} {role:<8} {pw}")
print("\nNote these passwords now: they are stored only as hashes and cannot be shown again.")
