from sqlalchemy.orm import Session

from app.database import get_engine
from app.seed import run_seed

if __name__ == "__main__":
    with Session(get_engine()) as session:
        counts = run_seed(session)
    print(f"Seed tamam: {counts['glasses']} gözlük, {counts['recommendation_rules']} öneri kuralı.")
