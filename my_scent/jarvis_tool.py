"""Outils My Scent : recommandations et gestion de collection."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from core.registre import outil
from my_scent.advisor import conseiller
from my_scent.enrichment import analyser_parfum


DB_PATH = os.environ.get("MY_SCENT_DB", "perfumes.db")


@outil(
    nom="recommander_parfum",
    description=(
        "Recommande un parfum de la collection My Scent selon la température, "
        "la météo et l'occasion. Utilise cet outil quand l'utilisateur demande "
        "quel parfum porter, lequel choisir ou une recommandation parfumée."
    ),
    parametres={
        "type": "object",
        "properties": {
            "temperature": {
                "type": "number",
                "description": "Température extérieure en degrés Celsius."
            },
            "weather": {
                "type": "string",
                "description": "Météo actuelle ou prévue."
            },
            "occasion": {
                "type": "string",
                "description": "Contexte : cours, daily, bureau, date, sortie ou occasion spéciale."
            }
        },
        "required": ["temperature", "weather", "occasion"]
    },
)
def recommander_parfum(
    temperature: float,
    weather: str,
    occasion: str,
) -> str:
    return conseiller(temperature, weather, occasion)


@outil(
    nom="enregistrer_parfum_porté",
    description=(
        "Enregistre un parfum porté dans l'historique My Scent. "
        "Utilise cet outil lorsque l'utilisateur indique qu'il a porté "
        "un parfum ou qu'il veut enregistrer son parfum du jour. "
        "Le nom du parfum doit être utilisé directement, sans demander son ID. "
        "Le parfum doit appartenir à la collection My Scent."
    ),
    parametres={
        "type": "object",
        "properties": {
            "perfume_name": {
                "type": "string",
                "description": (
                    "Nom du parfum porté, tel que l'utilisateur le donne "
                    "(exemples : Y, Liquid Brun, Ombre Nomade, Naxos)."
                )
            },
            "perfume_id": {
                "type": "integer",
                "description": (
                    "ID du parfum dans My Scent, uniquement si déjà connu. "
                    "Ne pas demander cet ID à l'utilisateur."
                )
            },
            "temperature": {
                "type": "number",
                "description": "Température extérieure au moment du port, si connue."
            },
            "weather": {
                "type": "string",
                "description": "Météo au moment du port, si connue."
            },
            "occasion": {
                "type": "string",
                "description": (
                    "Contexte du port : cours, daily, bureau, date, "
                    "sortie ou occasion spéciale."
                )
            },
            "rating": {
                "type": "integer",
                "description": "Note personnelle de 0 à 10, si donnée."
            },
            "comment": {
                "type": "string",
                "description": "Commentaire personnel facultatif."
            }
        },
        "required": ["perfume_name"]
    },
)
def enregistrer_parfum_porté(
    perfume_name: str,
    perfume_id: int | None = None,
    temperature: float | None = None,
    weather: str = "",
    occasion: str = "",
    rating: int | None = None,
    comment: str = "",
) -> str:
    con = sqlite3.connect(DB_PATH)

    try:
        perfume_name = perfume_name.strip()

        if not perfume_name:
            return "Il me faut le nom du parfum que tu as porté."

        # Si l'ID est fourni, on le vérifie.
        if perfume_id is not None:
            perfume = con.execute(
                """
                SELECT id, name, brand
                FROM perfumes
                WHERE id = ?
                """,
                (perfume_id,),
            ).fetchone()

            if not perfume:
                return f"Aucun parfum avec l'ID {perfume_id} dans ta collection."

            # Sécurité : si le nom et l'ID ne correspondent pas, on refuse.
            if perfume[1].strip().casefold() != perfume_name.casefold():
                return (
                    f"Le nom « {perfume_name} » ne correspond pas "
                    f"au parfum associé à l'ID {perfume_id}."
                )

        else:
            # Recherche exacte insensible à la casse.
            perfume = con.execute(
                """
                SELECT id, name, brand
                FROM perfumes
                WHERE name = ? COLLATE NOCASE
                LIMIT 1
                """,
                (perfume_name,),
            ).fetchone()

            # Si l'utilisateur fait une petite faute ou donne un nom
            # légèrement différent, on tente une recherche partielle.
            if not perfume:
                perfume = con.execute(
                    """
                    SELECT id, name, brand
                    FROM perfumes
                    WHERE name LIKE ? COLLATE NOCASE
                    ORDER BY LENGTH(name)
                    LIMIT 1
                    """,
                    (f"%{perfume_name}%",),
                ).fetchone()

            if not perfume:
                return (
                    f"Je ne trouve pas « {perfume_name} » dans ta collection My Scent."
                )

            perfume_id = perfume[0]

        if rating is not None and not 0 <= rating <= 10:
            return "La note doit être comprise entre 0 et 10."

        con.execute(
            """
            INSERT INTO wear_history (
                perfume_id,
                worn_at,
                temperature,
                weather,
                occasion,
                rating,
                comment
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                perfume_id,
                datetime.now(ZoneInfo("Europe/Paris")).isoformat(timespec="seconds"),
                temperature,
                weather.strip(),
                occasion.strip(),
                rating,
                comment.strip(),
            ),
        )

        con.commit()

        return (
            f"✅ {perfume[2]} {perfume[1]} a été enregistré dans ton historique."
        )

    finally:
        con.close()


@outil(
    nom="lister_collection_my_scent",
    description=(
        "Liste les parfums actuellement présents dans la collection My Scent "
        "de l'utilisateur. Utilise cet outil lorsque l'utilisateur demande "
        "quels sont ses parfums, sa collection, ou veut voir l'ensemble de "
        "ses parfums. Ne demande jamais les IDs."
    ),
    parametres={
        "type": "object",
        "properties": {}
    },
)
def lister_collection_my_scent():
    """Retourne la collection My Scent complète."""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    try:
        rows = con.execute(
            """
            SELECT name, brand, concentration
            FROM perfumes
            ORDER BY id
            """
        ).fetchall()
    finally:
        con.close()

    if not rows:
        return "Ta collection My Scent est actuellement vide."

    lignes = []
    for i, row in enumerate(rows, 1):
        concentration = f" — {row['concentration']}" if row["concentration"] else ""
        lignes.append(
            f"{i}. {row['name']} — {row['brand']}{concentration}"
        )

    return (
        f"Tu as {len(rows)} parfums dans ta collection My Scent :\n"
        + "\n".join(lignes)
    )


@outil(
    nom="ajouter_parfum",
    description=(
        "Ajoute un nouveau parfum à la collection My Scent et enrichit "
        "automatiquement sa fiche avec ses notes, son style, ses saisons, "
        "sa météo idéale et ses scores grâce à une recherche web et à l'IA. "
        "Utilise cet outil lorsque l'utilisateur indique qu'il possède, "
        "a acheté ou veut ajouter un nouveau parfum."
    ),
    parametres={
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "Nom du parfum."
            },
            "brand": {
                "type": "string",
                "description": "Marque ou maison du parfum."
            },
            "concentration": {
                "type": "string",
                "description": "EDT, EDP, Extrait, Parfum, etc., si connue."
            },
            "year": {
                "type": "integer",
                "description": "Année de sortie si connue."
            }
        },
        "required": ["name", "brand"]
    },
    lent=True,
    phrase_attente="Je regarde ça et je complète sa fiche.",
)
def ajouter_parfum(
    name: str,
    brand: str,
    concentration: str = "",
    year: int | None = None,
) -> str:

    name = name.strip()
    brand = brand.strip()
    concentration = concentration.strip() or None

    if not name or not brand:
        return "Il me faut le nom du parfum et sa marque."

    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")

    try:
        existing = con.execute(
            """
            SELECT id, name, brand, concentration
            FROM perfumes
            WHERE brand = ? COLLATE NOCASE
              AND name = ? COLLATE NOCASE
            ORDER BY
                CASE
                    WHEN concentration = ? THEN 0
                    WHEN concentration IS NULL THEN 1
                    ELSE 2
                END,
                id
            LIMIT 1
            """,
            (brand, name, concentration),
        ).fetchone()

        if existing:
            return (
                f"{existing[2]} {existing[1]}"
                + (f" ({existing[3]})" if existing[3] else "")
                + " est déjà dans ta collection."
            )

        # Recherche + analyse AVANT insertion :
        # si l'enrichissement échoue, on ne pollue pas la DB.
        data = analyser_parfum(name, brand, concentration or "")

        final_year = year if year is not None else data.get("year")

        cursor = con.execute(
            """
            INSERT INTO perfumes
                (name, brand, concentration, year)
            VALUES (?, ?, ?, ?)
            """,
            (name, brand, concentration, final_year),
        )

        perfume_id = cursor.lastrowid

        # La sensibilité personnelle à la consommation ne peut pas être
        # devinée par l'IA : 5 = valeur neutre.
        con.execute(
            """
            INSERT INTO perfume_profiles (
                perfume_id,
                season,
                weather,
                occasion,
                style,
                sweetness,
                freshness,
                projection,
                longevity,
                cost_level,
                course_score,
                daily_score,
                date_score,
                special_score,
                preservation,
                usage_cost_sensitivity
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 5)
            """,
            (
                perfume_id,
                data.get("season", ""),
                data.get("weather", ""),
                data.get("occasion", ""),
                data.get("style", ""),
                data["sweetness"],
                data["freshness"],
                data["projection"],
                data["longevity"],
                data["cost_level"],
                data["course_score"],
                data["daily_score"],
                data["date_score"],
                data["special_score"],
                data["preservation"],
            ),
        )

        for note in data.get("notes", []):
            note_name = note["name"]
            position = note["position"]

            con.execute(
                "INSERT OR IGNORE INTO notes (name) VALUES (?)",
                (note_name,),
            )

            note_id = con.execute(
                "SELECT id FROM notes WHERE name = ?",
                (note_name,),
            ).fetchone()[0]

            con.execute(
                """
                INSERT OR IGNORE INTO perfume_notes
                    (perfume_id, note_id, position)
                VALUES (?, ?, ?)
                """,
                (perfume_id, note_id, position),
            )

        con.commit()

        notes = ", ".join(n["name"] for n in data["notes"][:6])

        resultat = (
            f"✅ {brand} {name}"
            + (f" ({concentration})" if concentration else "")
            + " a été ajouté à ta collection My Scent."
        )

        if data.get("season"):
            resultat += f" Saison : {data['season']}."
        if notes:
            resultat += f" Notes : {notes}."

        return resultat

    except Exception:
        con.rollback()
        raise

    finally:
        con.close()
