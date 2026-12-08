import config
from database.db import init_db

if __name__ == "__main__":
    init_db()
    print(f"Database ready at {config.DATABASE_PATH}")
