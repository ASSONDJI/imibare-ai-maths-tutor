"""First-start setup for a hosted deployment (Hugging Face Space). Does nothing on a laptop that already has its data.
  - HF_DATASET (+ HF_TOKEN): downloads chunks.json from a PRIVATE dataset repo, so the REB texts are never in the public code repository.
  - ADMIN_PASSWORD / DEMO_PASSWORD: creates the admin account, and demo teacher1 and learner1 accounts, if they do not exist yet.
Free Spaces forget their disk on restart: accounts created by learners are lost, the accounts above are recreated."""
import os, shutil
from . import config as C, db, security as sec


def fetch_chunks():
    if C.PROCESSED.exists() or not os.getenv("HF_DATASET"):
        return False
    from huggingface_hub import hf_hub_download
    path = hf_hub_download(repo_id=os.environ["HF_DATASET"], filename="chunks.json", repo_type="dataset", token=os.getenv("HF_TOKEN") or None)
    C.PROCESSED.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(path, C.PROCESSED)
    return True


def seed_accounts():
    made = []
    for env, users in (("ADMIN_PASSWORD", [("admin", "Administrator", "admin")]),
                       ("DEMO_PASSWORD", [("teacher1", "Demo Teacher", "teacher"), ("learner1", "Demo Learner", "student")])):
        pw = os.getenv(env)
        if not pw:
            continue
        for username, name, role in users:
            if not db.get_user_by_name(username):
                db.create_user(username, name, role, sec.hash_password(pw))
                made.append(username)
    return made


def run():
    try:
        fetch_chunks()
    except Exception as e:  # noqa: BLE001 - the app must still start and answer /health
        print(f"[bootstrap] could not fetch data: {type(e).__name__}: {str(e)[:150]}")
    seed_accounts()
