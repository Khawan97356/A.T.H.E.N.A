import os

# create_engine() a besoin d'une URL, même si aucun test ne se connecte.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://athena:athena@localhost:5433/athena",
)
