"""Enrichissement automatique des parfums My Scent."""

from __future__ import annotations

import json
import re

from ddgs import DDGS

from core.llm import llm


def _rechercher_parfum(name: str, brand: str) -> str:
    """Recherche quelques sources publiques pour identifier le parfum."""
    requetes = [
        f"{brand} {name} perfume notes fragrance",
        f"{brand} {name} fragrantica",
        f"{brand} {name} parfumo",
    ]

    morceaux = []

    try:
        with DDGS() as ddgs:
            for requete in requetes:
                try:
                    resultats = ddgs.text(
                        requete,
                        max_results=3,
                    )

                    for resultat in resultats:
                        titre = resultat.get("title", "")
                        extrait = resultat.get("body", "")
                        url = resultat.get("href", "")

                        if titre or extrait:
                            morceaux.append(
                                f"TITRE: {titre}\n"
                                f"URL: {url}\n"
                                f"EXTRAIT: {extrait}"
                            )
                except Exception:
                    continue
    except Exception:
        pass

    return "\n\n".join(morceaux[:9])[:12000]


def _extraire_json(texte: str) -> dict:
    """Extrait un objet JSON depuis la réponse du modèle."""
    texte = texte.strip()

    blocs = re.findall(
        r"```(?:json)?\s*(\{.*?\})\s*```",
        texte,
        re.DOTALL,
    )

    candidats = blocs or re.findall(
        r"\{.*\}",
        texte,
        re.DOTALL,
    )

    for candidat in reversed(candidats):
        try:
            data = json.loads(candidat)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            continue

    raise ValueError(
        "Réponse JSON introuvable. Réponse du modèle : "
        + texte[:2000]
    )


def _appel_llm_json(prompt: str) -> dict:
    """Appelle DeepSeek et récupère son JSON."""
    reponse = llm().repondre(
        prompt,
        historique=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
        outils=[],
    )

    texte = ""

    content = getattr(reponse, "content", None)

    if content:
        for bloc in content:
            valeur = getattr(bloc, "text", None)
            if valeur:
                texte += str(valeur)

    if not texte:
        texte = str(getattr(reponse, "text", "") or "")

    if not texte:
        raise ValueError(
            "DeepSeek a retourné une réponse vide. "
            f"Réponse brute : {reponse!r}"
        )

    return _extraire_json(texte)


def _score(valeur) -> int:
    try:
        return max(0, min(10, int(round(float(valeur)))))
    except Exception:
        return 0


def _nettoyer_notes(notes) -> list[dict]:
    if not isinstance(notes, list):
        return []

    resultat = []
    positions = {"top", "heart", "base", "unknown"}

    for note in notes:
        if not isinstance(note, dict):
            continue

        nom = str(note.get("name", "")).strip()
        position = str(
            note.get("position", "unknown")
        ).strip().lower()

        if not nom:
            continue

        if position not in positions:
            position = "unknown"

        resultat.append(
            {
                "name": nom,
                "position": position,
            }
        )

    return resultat[:10]


def analyser_parfum(
    name: str,
    brand: str,
    concentration: str = "",
) -> dict:
    """Recherche et enrichit automatiquement un parfum."""

    sources = _rechercher_parfum(name, brand)

    # =========================================================
    # PROFIL — réponse volontairement très courte
    # =========================================================

    prompt_profil = f"""
Parfum : {brand} {name}
Concentration : {concentration or "inconnue"}

Sources :
{sources}

Réponds UNIQUEMENT avec UNE SEULE LIGNE JSON.
Aucun Markdown. Aucun texte supplémentaire.

Format :
{{"year":2015,"season":"automne,hiver","weather":"froid,tempéré","occasion":"date,soirée","style":"gourmand,vanillé","sweetness":8,"freshness":4,"projection":8,"longevity":8,"cost_level":9,"course_score":2,"daily_score":5,"date_score":9,"special_score":9,"preservation":8}}

Règles :
- scores 0 à 10 ;
- year = null si inconnu ;
- cost_level = prix du parfum sur le marché ;
- course_score = pertinence pour les cours ;
- daily_score = pertinence daily ;
- date_score = pertinence rendez-vous ;
- special_score = pertinence occasion spéciale ;
- preservation = intérêt à préserver le parfum ;
- aucune note olfactive ici.
"""

    profil = _appel_llm_json(prompt_profil)

    # =========================================================
    # NOTES — deuxième réponse courte
    # =========================================================

    prompt_notes = f"""
Parfum : {brand} {name}

Sources :
{sources}

Réponds UNIQUEMENT avec UNE SEULE LIGNE JSON.
Aucun Markdown. Aucun texte supplémentaire.

Format :
{{"notes":[{{"name":"Lavender","position":"top"}},{{"name":"Honey","position":"heart"}},{{"name":"Vanilla","position":"base"}}]}}

Positions autorisées :
top, heart, base, unknown

Maximum 10 notes.
Utilise uniquement les notes confirmées par les sources.
"""

    notes_data = _appel_llm_json(prompt_notes)

    return {
        "year": profil.get("year"),
        "season": str(profil.get("season", "")).strip(),
        "weather": str(profil.get("weather", "")).strip(),
        "occasion": str(profil.get("occasion", "")).strip(),
        "style": str(profil.get("style", "")).strip(),
        "sweetness": _score(profil.get("sweetness")),
        "freshness": _score(profil.get("freshness")),
        "projection": _score(profil.get("projection")),
        "longevity": _score(profil.get("longevity")),
        "cost_level": _score(profil.get("cost_level")),
        "course_score": _score(profil.get("course_score")),
        "daily_score": _score(profil.get("daily_score")),
        "date_score": _score(profil.get("date_score")),
        "special_score": _score(profil.get("special_score")),
        "preservation": _score(profil.get("preservation")),
        "notes": _nettoyer_notes(notes_data.get("notes")),
    }
