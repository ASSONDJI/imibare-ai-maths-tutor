"""Publish the tutor on Hugging Face (free): a PRIVATE dataset with chunks.json (REB texts stay out of public code) and a public Docker Space with the app.
  1. Create a free account at huggingface.co, then Settings > Access Tokens > New token with role "Write". Copy it.
  2. export HF_TOKEN=hf_xxx     (in your terminal only, never in a file you commit)
  3. python scripts/hf_deploy.py --user YOUR_HF_USERNAME [--space imibare-maths-tutor]
The script reads your .env for GROQ_API_KEY / GEMINI_API_KEY and stores them as Space secrets (never in the code). It prints the admin and demo passwords once."""
import argparse, os, pathlib, secrets, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config as C  # noqa: E402  (loads .env)

FRONT = """---
title: Imibare Maths Tutor
emoji: ➗
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: Grounded AI maths tutor for Rwandan Senior 4 students
---

"""
IGNORE = [".git/*", ".venv/*", "venv/*", "__pycache__/*", "*/__pycache__/*", ".pytest_cache/*", ".idea/*", ".env", "data/raw/*", "data/processed/*", "data/*.db", "data/.jwt_secret",
          "eval/rating/*", "tests/*", "*.pyc"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--user", required=True); p.add_argument("--space", default="imibare-maths-tutor"); p.add_argument("--data", default="imibare-data")
    a = p.parse_args()
    token = os.getenv("HF_TOKEN")
    if not token:
        sys.exit("Set HF_TOKEN first (see the top of this file).")
    if not C.PROCESSED.exists():
        sys.exit(f"{C.PROCESSED} not found: run the extraction first.")
    from huggingface_hub import HfApi
    api = HfApi(token=token)
    dataset, space = f"{a.user}/{a.data}", f"{a.user}/{a.space}"
    api.create_repo(dataset, repo_type="dataset", private=True, exist_ok=True)
    api.upload_file(path_or_fileobj=str(C.PROCESSED), path_in_repo="chunks.json", repo_id=dataset, repo_type="dataset", commit_message="chunks.json (private)")
    api.create_repo(space, repo_type="space", space_sdk="docker", private=False, exist_ok=True)
    admin_pw, demo_pw, jwt = secrets.token_urlsafe(9), secrets.token_urlsafe(9), secrets.token_hex(32)
    secrets_ = {"HF_TOKEN": token, "HF_DATASET": dataset, "JWT_SECRET": jwt, "ADMIN_PASSWORD": admin_pw, "DEMO_PASSWORD": demo_pw,
                "GROQ_API_KEY": C.GROQ_API_KEY or "", "GEMINI_API_KEY": C.GEMINI_API_KEY or "", "OPENROUTER_API_KEY": C.OPENROUTER_API_KEY or ""}
    for k, v in secrets_.items():
        if v:
            api.add_space_secret(space, k, v)
    for k, v in {"DEFAULT_PROVIDER": C.DEFAULT_PROVIDER, "GEMINI_MODEL": C.MODELS["gemini"], "MIN_SCORE": str(C.MIN_SCORE)}.items():
        api.add_space_variable(space, k, v)
    api.upload_folder(repo_id=space, repo_type="space", folder_path=str(ROOT), ignore_patterns=IGNORE, commit_message="Deploy Imibare")
    readme = (ROOT / "README.md").read_text()
    api.upload_file(path_or_fileobj=(FRONT + readme).encode(), path_in_repo="README.md", repo_id=space, repo_type="space", commit_message="Space metadata")
    host = f"https://{a.user}-{a.space}.hf.space".lower()
    print(f"\nDeployed. The first build takes 3 to 6 minutes.\n  Space page : https://huggingface.co/spaces/{space}\n  Direct app : {host}   (open this one on phones: it is full-screen HTTPS, so install and microphone work)")
    print(f"\nAccounts (shown once, note them): admin / {admin_pw}   teacher1 and learner1 / {demo_pw}\nLearners can also create their own account on the sign-in page.")


if __name__ == "__main__":
    main()
