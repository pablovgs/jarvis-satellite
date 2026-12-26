import os
import sqlite3
from pathlib import Path


DB_PATH = Path(os.environ.get("MY_SCENT_DB", "perfumes.db"))


def _connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def _temperature_fit(row, temperature):
    """
    Compatibilité avec la température.

    Froid :
      -> sucrosité, projection et tenue sont favorisées
      -> fraîcheur moins importante

    Doux :
      -> équilibre entre fraîcheur, sucrosité et puissance

    Chaud :
      -> fraîcheur favorisée
      -> forte sucrosité et forte puissance pénalisées
    """

    freshness = row["freshness"]
    sweetness = row["sweetness"]
    projection = row["projection"]
    longevity = row["longevity"]

    puissance = (projection + longevity) / 2

    if temperature <= 8:
        score = (
            sweetness * 0.40
            + puissance * 0.40
            + (10 - freshness) * 0.20
        )

    elif temperature <= 14:
        score = (
            sweetness * 0.35
            + puissance * 0.30
            + freshness * 0.35
        )

    elif temperature <= 20:
        score = (
            sweetness * 0.25
            + puissance * 0.20
            + freshness * 0.55
        )

    elif temperature <= 27:
        score = (
            freshness * 0.65
            + (10 - sweetness) * 0.20
            + (10 - puissance) * 0.15
        )

    else:
        score = (
            freshness * 0.75
            + (10 - sweetness) * 0.15
            + (10 - puissance) * 0.10
        )

    return round(score, 2)

def _weather_score(profile_weather, weather):
    if not profile_weather or not weather:
        return 5

    values = [x.strip().lower() for x in profile_weather.split(",")]
    weather = weather.lower().strip()

    if weather in values:
        return 10

    if weather in ("soleil", "ensoleillé") and "chaud" in values:
        return 8

    if weather == "pluie" and "doux" in values:
        return 7

    if weather == "froid" and "froid" in values:
        return 10

    if weather == "sec" and "sec" in values:
        return 10

    return 5


def _occasion_score(row, occasion):
    occasion = occasion.lower().strip()

    if occasion == "cours":
        return row["course_score"]

    if occasion in ("daily", "bureau"):
        return row["daily_score"]

    if occasion in ("date", "séduction", "sortie"):
        return row["date_score"]

    if occasion in ("special", "occasion"):
        return row["special_score"]

    return row["daily_score"]


def _personal_score(row, occasion):
    """
    Préférences personnelles.

    Cours :
      le prix et la préservation comptent énormément.

    Daily :
      même logique, mais légèrement moins stricte.

    Date / sortie :
      le prix devient secondaire.

    Occasion spéciale :
      on assume les grosses pièces.
    """

    occasion = occasion.lower().strip()

    sensitivity = row["usage_cost_sensitivity"]
    preservation = row["preservation"]

    if occasion == "cours":
        return (
            (10 - sensitivity) * 0.60
            + (10 - preservation) * 0.40
        )

    if occasion in ("daily", "bureau"):
        return (
            (10 - sensitivity) * 0.50
            + (10 - preservation) * 0.30
            + row["daily_score"] * 0.20
        )

    if occasion in ("date", "séduction", "sortie"):
        return (
            row["date_score"] * 0.60
            + row["special_score"] * 0.25
            + (10 - preservation) * 0.15
        )

    if occasion in ("special", "occasion"):
        return (
            row["special_score"] * 0.60
            + row["date_score"] * 0.30
            + row["projection"] * 0.10
        )

    return row["daily_score"]


def _historique_penalite(con, perfume_id):
    """
    Pénalité légère basée sur le dernier port du parfum.

    < 1 jour  : -1.20
    < 2 jours : -0.70
    < 4 jours : -0.30
    < 7 jours : -0.10
    >= 7 jours ou jamais porté : 0
    """
    row = con.execute(
        """
        SELECT worn_at
        FROM wear_history
        WHERE perfume_id = ?
        ORDER BY worn_at DESC
        LIMIT 1
        """,
        (perfume_id,),
    ).fetchone()

    if not row:
        return 0.0

    from datetime import datetime, timezone

    try:
        worn_at = row["worn_at"]
        worn = datetime.fromisoformat(
            worn_at.replace("Z", "+00:00")
        )

        if worn.tzinfo is None:
            worn = worn.replace(tzinfo=timezone.utc)

        now = datetime.now(timezone.utc)
        days = (now - worn).total_seconds() / 86400

    except Exception:
        return 0.0

    if days < 1:
        return 1.20
    if days < 2:
        return 0.70
    if days < 4:
        return 0.30
    if days < 7:
        return 0.10

    return 0.0


def recommander(
    temperature,
    weather,
    occasion,
    top_n=5,
):
    con = _connect()

    rows = con.execute("""
        SELECT
            p.id,
            p.name,
            p.brand,
            p.concentration,

            pp.weather,
            pp.style,

            pp.sweetness,
            pp.freshness,
            pp.projection,
            pp.longevity,

            pp.cost_level,
            pp.usage_cost_sensitivity,
            pp.course_score,
            pp.daily_score,
            pp.date_score,
            pp.special_score,
            pp.preservation

        FROM perfumes p
        JOIN perfume_profiles pp
            ON pp.perfume_id = p.id
    """).fetchall()

    results = []

    for row in rows:
        occasion_score = _occasion_score(row, occasion)
        weather_score = _weather_score(row["weather"], weather)
        temperature_score = _temperature_fit(row, temperature)
        personal_score = _personal_score(row, occasion)
        rotation_penalty = _historique_penalite(con, row["id"])

        # Pondération principale
        #
        # Occasion       = 35 %
        # Température    = 20 %
        # Météo          = 10 %
        # Profil perso   = 35 %
        #
        # Pour les cours, le profil perso incorpore fortement
        # le coût et la préservation.
        score = (
            occasion_score * 0.35
            + temperature_score * 0.20
            + weather_score * 0.10
            + personal_score * 0.35
            - rotation_penalty
        )

        results.append({
            "id": row["id"],
            "name": row["name"],
            "brand": row["brand"],
            "concentration": row["concentration"],
            "score": round(score, 2),
            "occasion_score": occasion_score,
            "temperature_score": temperature_score,
            "weather_score": weather_score,
            "personal_score": round(personal_score, 2),
            "cost_level": row["cost_level"],
            "preservation": row["preservation"],
            "style": row["style"],
        })

    results.sort(key=lambda x: x["score"], reverse=True)
    con.close()

    return results[:top_n]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="My Scent recommendation engine"
    )

    parser.add_argument(
        "--temperature",
        type=float,
        required=True,
    )

    parser.add_argument(
        "--weather",
        required=True,
    )

    parser.add_argument(
        "--occasion",
        required=True,
    )

    parser.add_argument(
        "--top",
        type=int,
        default=5,
    )

    args = parser.parse_args()

    results = recommander(
        temperature=args.temperature,
        weather=args.weather,
        occasion=args.occasion,
        top_n=args.top,
    )

    print()
    print("🌸 MY SCENT — RECOMMANDATIONS")
    print(
        f"{args.temperature:g}°C · "
        f"{args.weather} · "
        f"{args.occasion}"
    )
    print("-" * 70)

    for i, perfume in enumerate(results, 1):
        print(
            f"{i}. {perfume['name']} — "
            f"{perfume['score']}/10"
        )

        print(
            f"   {perfume['brand']} · "
            f"{perfume['concentration']} · "
            f"{perfume['style']}"
        )

        print(
            f"   contexte={perfume['occasion_score']}/10 | "
            f"température={perfume['temperature_score']}/10 | "
            f"météo={perfume['weather_score']}/10 | "
            f"perso={perfume['personal_score']}/10 | "
            f"coût={perfume['cost_level']}/10 | "
            f"préservation={perfume['preservation']}/10"
        )

        print()
