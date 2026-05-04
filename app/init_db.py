from .config import get_settings
from .db import init_db

def main() -> None:
    settings = get_settings()
    init_db(settings.db_path)
    print(f"Initialized DB at {settings.db_path}")

if __name__ == "__main__":
    main()
