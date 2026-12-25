import pathlib, secrets

env = pathlib.Path(__file__).with_name(".env")
if not env.exists():
    env.write_text(f"SECRET_KEY={secrets.token_hex(32)}\nADMIN_PASSWORD={secrets.token_urlsafe(9)}\n")
    print("Created .env. Your admin password is inside it.")

from app import create_app

if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
