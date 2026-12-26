"""Moteur de layering My Scent basé sur la base de compatibilités."""

from pathlib import Path
import os
import sqlite3


DB_PATH = Path(os.environ.get("MY_SCENT_DB", "perfumes.db"))


def _connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def compatibilite_layering(perfume_id, cream_id):
    """Retourne la compatibilité enregistrée en DB."""

    con = _connect()

    row = con.execute(
        """
        SELECT
            lc.perfume_id,
            lc.layering_product_id,
            p.name AS perfume,
            p.brand AS perfume_brand,
            lp.name AS cream,
            lp.brand AS cream_brand,
            lc.score,
            lc.level,
            lc.recommendation,
            lc.effect,
            lc.reason,
            lc.confidence,
            lc.basis,
            lc.source_url
        FROM layering_compatibility lc
        JOIN perfumes p
            ON p.id = lc.perfume_id
        JOIN layering_products lp
            ON lp.id = lc.layering_product_id
        WHERE lc.perfume_id = ?
          AND lc.layering_product_id = ?
          AND lp.active = 1
        """,
        (perfume_id, cream_id),
    ).fetchone()

    con.close()

    if not row:
        raise ValueError(
            f"Aucune compatibilité enregistrée pour "
            f"parfum={perfume_id}, crème={cream_id}"
        )

    return dict(row)


def recommander_layering(perfume_id, min_score=6.8):
    """
    Retourne les layerings recommandables pour un parfum.

    Les scores et raisons viennent exclusivement de la DB.
    """

    con = _connect()

    rows = con.execute(
        """
        SELECT
            lc.perfume_id,
            lc.layering_product_id,
            p.name AS perfume,
            p.brand AS perfume_brand,
            lp.name AS cream,
            lp.brand AS cream_brand,
            lc.score,
            lc.level,
            lc.recommendation,
            lc.effect,
            lc.reason,
            lc.confidence,
            lc.basis,
            lc.source_url
        FROM layering_compatibility lc
        JOIN perfumes p
            ON p.id = lc.perfume_id
        JOIN layering_products lp
            ON lp.id = lc.layering_product_id
        WHERE lc.perfume_id = ?
          AND lp.active = 1
          AND lc.recommendation = 1
          AND lc.score >= ?
        ORDER BY lc.score DESC
        """,
        (perfume_id, min_score),
    ).fetchall()

    con.close()

    return [dict(row) for row in rows]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="My Scent - recommandations de layering"
    )

    parser.add_argument(
        "--perfume-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--min-score",
        type=float,
        default=6.8,
    )

    args = parser.parse_args()

    results = recommander_layering(
        args.perfume_id,
        min_score=args.min_score,
    )

    print()
    print("🌸 MY SCENT — LAYERING")
    print("=" * 70)

    if not results:
        print("Aucun layering recommandé.")

    for i, result in enumerate(results, 1):
        print(
            f"{i}. {result['cream']} — "
            f"{result['score']}/10 — "
            f"{result['level']}"
        )

        print(f"   Effet : {result['effect']}")
        print(f"   Pourquoi : {result['reason']}")
        print(f"   Confiance : {result['confidence']}")
        print(f"   Base : {result['basis']}")
        print()
