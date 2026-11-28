"""Create an account. The password is typed here (hidden), never put on the command line.
python scripts/create_user.py admin1 admin "Malaika"      # roles: admin, teacher, student"""
import getpass, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from app import db, security

if len(sys.argv) < 4 or sys.argv[2] not in ("admin", "teacher", "student"):
    sys.exit(__doc__)
username, role, name = sys.argv[1].lower(), sys.argv[2], sys.argv[3]
pw = getpass.getpass("Password (min 8 characters): ")
if len(pw) < 8 or pw != getpass.getpass("Repeat: "):
    sys.exit("Passwords differ or are shorter than 8 characters.")
if db.get_user_by_name(username):
    sys.exit("That username exists already.")
print("created user id", db.create_user(username, name, role, security.hash_password(pw)))
