import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.llm import llm
from my_scent.engine import recommander
from my_scent.layering import recommander_layering


def _layering_autorise(occasion):
    """
    Détermine si My Scent peut proposer un layering spontanément.

    Le layering reste un bonus : le parfum seul est le comportement
    par défaut pour les contextes ordinaires.
    """
    occasion = str(occasion).strip().lower()

    if occasion in {"cours", "bureau"}:
        return False, 0

    if occasion == "daily":
        return False, 0

    if occasion == "sortie":
        return True, 8.0

    if occasion in {"date", "soirée", "soiree", "occasion spéciale", "occasion speciale"}:
        return True, 8.0

    return False, 0


def conseiller(temperature, weather, occasion):
    recommandations = recommander(
        temperature=temperature,
        weather=weather,
        occasion=occasion,
        top_n=5,
    )

    if not recommandations:
        return "Je n'ai trouvé aucun parfum adapté."

    layering_autorise, seuil_layering = _layering_autorise(occasion)

    # =========================================================
    # LAYERING — uniquement si le contexte le justifie
    # =========================================================

    layering_parfum = {}

    if layering_autorise:
        for recommandation in recommandations:
            perfume_id = recommandation.get("id")

            if perfume_id is None:
                continue

            try:
                layerings = recommander_layering(
                    perfume_id,
                    min_score=seuil_layering,
                )
            except Exception:
                layerings = []

            if layerings:
                layering_parfum[recommandation["name"]] = layerings

    contexte_recommandations = "\n".join(
        f"{i}. {r['name']} — {r['score']}/10 "
        f"(contexte {r['occasion_score']}/10, "
        f"température {r['temperature_score']}/10, "
        f"météo {r['weather_score']}/10, "
        f"perso {r['personal_score']}/10, "
        f"coût {r['cost_level']}/10, "
        f"préservation {r['preservation']}/10) "
        f"| style: {r['style']}"
        for i, r in enumerate(recommandations, 1)
    )

    if layering_parfum:
        contexte_layering = []

        for perfume_name, layerings in layering_parfum.items():
            contexte_layering.append(
                f"Parfum : {perfume_name}"
            )

            for layering in layerings:
                contexte_layering.append(
                    f"- {layering['cream']} "
                    f"({layering['cream_brand']}) : "
                    f"{layering['score']}/10 — "
                    f"{layering['level']}. "
                    f"Effet : {layering['effect']}. "
                    f"Pourquoi : {layering['reason']}."
                )

        contexte_layering = "\n".join(contexte_layering)
    else:
        contexte_layering = (
            "Aucun layering suffisamment pertinent n'est disponible "
            "pour cette situation."
        )

    if layering_autorise:
        instructions_layering = """
Le layering peut être envisagé car le contexte s'y prête.

IMPORTANT :
- Le layering est OPTIONNEL, jamais obligatoire.
- Tu dois d'abord choisir le parfum qui convient le mieux.
- Si le parfum est meilleur seul, recommande-le seul.
- Ne propose un layering que s'il apporte réellement quelque chose.
- Tu peux parfaitement répondre uniquement avec le parfum, sans crème.
- Tu ne peux proposer QUE les layerings présents dans les données fournies.
- N'invente jamais une association avec une autre crème ou un autre produit.
- Si tu proposes un layering, explique brièvement ce qu'il apporte.
"""
    else:
        instructions_layering = """
Le parfum doit être porté SEUL.

IMPORTANT :
- NE PROPOSE PAS de layering spontanément.
- NE MENTIONNE PAS les crèmes.
- Le but est de permettre de profiter du parfum sur peau sans artifice.
"""

    prompt = f"""
Tu es Jarvis, mon conseiller personnel en parfumerie.

Ta mission est de transformer le classement calculé par My Scent en une
recommandation naturelle, comme un ami qui connaît très bien mes parfums.

Contexte :
- Température : {temperature}°C
- Météo : {weather}
- Occasion : {occasion}

Classement My Scent :
{contexte_recommandations}

Données de layering éventuellement disponibles :
{contexte_layering}

{instructions_layering}

Règles générales :
- Le classement et les scores sont calculés par My Scent : ne les recalcule pas.
- Choisis naturellement le meilleur parfum parmi les recommandations.
- Tu peux mentionner les notes, le style, le caractère ou l'ambiance du parfum
  lorsqu'ils sont présents dans les données.
- Tu peux utiliser les scores pour déterminer quel parfum privilégier, mais
  NE PARLE PAS des scores techniques dans ta réponse.
- Ne parle PAS de "score personnel", "score contexte", "score météo",
  "température X/10", "coût", "préservation" ou de pondérations.
- Ne parle pas comme un système de recommandation ou une IA.
- N'invente aucune caractéristique qui n'est pas présente dans les données.
- N'invente pas de tenue, de projection, de nombre de sprays ou de performance.
- N'invente aucun layering.
- La réponse doit être naturelle, fluide et personnalisée.
- IMPORTANT : dans ce projet, "date" signifie toujours un rendez-vous amoureux.
  Pour cet usage, écris toujours "un date" et jamais "une date".
  Tu peux aussi dire "rendez-vous" si la formulation est plus naturelle.
- Tu peux proposer une deuxième option si elle apporte quelque chose de différent.
- Maximum 4 phrases.
- Évite les formulations robotiques comme "il arrive en première position",
  "avec une note de X/10" ou "selon les données fournies".

Réponds comme si tu me conseillais directement :
"Je partirais sur..." / "Aujourd'hui je mettrais..." / "Si j'étais toi..."
"""

    modele = llm()

    reponse = modele.repondre(
        prompt,
        [{"role": "user", "content": "Donne-moi la recommandation."}],
        [],
    )

    return reponse.content[0].text


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="My Scent - conseiller DeepSeek"
    )

    parser.add_argument("--temperature", type=float, required=True)
    parser.add_argument("--weather", required=True)
    parser.add_argument("--occasion", required=True)

    args = parser.parse_args()

    print("\n🌸 MY SCENT — JARVIS")
    print("=" * 70)
    print(conseiller(args.temperature, args.weather, args.occasion))
