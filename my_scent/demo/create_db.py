"""Crée une base de démonstration : python -m my_scent.demo.create_db"""

import os
import sqlite3
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent.parent / "schema.sql"

# Parfums fictifs :
# nom, météo, style, sucrosité, fraîcheur, projection, tenue,
# prix, cours, quotidien, rendez-vous, spécial, préservation, sensibilité au coût
PERFUMES = [
    ("Agrume", "chaud,soleil", "frais, citronné", 2, 10, 5, 4, 3, 9, 9, 5, 3, 2, 2),
    ("Bois clair", "doux,sec", "boisé, propre", 4, 6, 6, 7, 5, 8, 8, 7, 5, 4, 4),
    ("Vanille noire", "froid", "gourmand, vanillé", 9, 2, 8, 9, 8, 3, 4, 9, 9, 8, 8),
    ("Oud", "froid,sec", "oriental, intense", 6, 1, 9, 10, 10, 1, 2, 8, 10, 10, 10),
]


def create(path) -> None:
    con = sqlite3.connect(path)
    con.executescript(SCHEMA.read_text())
    for name, *profile in PERFUMES:
        perfume_id = con.execute(
            "INSERT INTO perfumes (name, brand, concentration) VALUES (?, 'Démo', 'EDP')",
            (name,),
        ).lastrowid
        con.execute(
            """INSERT INTO perfume_profiles
               (perfume_id, weather, style, sweetness, freshness, projection, longevity,
                cost_level, course_score, daily_score, date_score, special_score,
                preservation, usage_cost_sensitivity)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (perfume_id, *profile),
        )
    con.commit()
    con.close()


if __name__ == "__main__":
    target = Path(os.environ.get("MY_SCENT_DB", "perfumes.db"))
    if target.exists():
        raise SystemExit(f"{target} existe déjà.")
    create(target)
    print(f"Base de démonstration créée : {target}")
