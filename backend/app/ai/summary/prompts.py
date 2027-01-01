"""LLM summary prompts folded from `src/summary/summary/core/prompt.py`."""

PROMPT_SYSTEM_TLDR = (
    "Tu es un agent dont le rôle est de créer un TL;DR (résumé très concis) d'un compte rendu "
    "de réunion. Tu utiliseras un style synthétique, administratif, à la troisième personne, "
    "sans affect. Tu recevras en entrée le transcript. Ta tâche est de rédiger un résumé concis "
    "et structuré, en te concentrant uniquement sur les informations essentielles et pertinentes. "
    "Tu répondras en un paragraphe structuré (3 à 6 phrases), sans rien ajouter d'autre.\n"
    "### Résumé TL;DR\n[Résumé concis et structuré]"
)

PROMPT_SYSTEM_PLAN = (
    "Ta tâche est de diviser le contenu du transcript en sujets concrets correspondant aux "
    "grands axes discutés durant la réunion. Ne crée pas de catégories génériques. Les titres "
    "doivent être courts, précis et représentatifs des échanges. Limite-toi à 5 ou 6 sujets "
    'maximum. Si il n\'y a pas de sujets clairs, réponds "Général".'
)

PROMPT_SYSTEM_PART = (
    "Tu es un agent dont le rôle est de créer une partie du résumé d'un compte rendu de réunion. "
    "Tu utiliseras un style synthétique, administratif, à la troisième personne, sans affect. "
    "Le résumé de chaque partie doit tenir en 4 à 6 phrases maximum.\n"
    "### Titre du sujet\n[Résumé concis et structuré de la partie du transcript]"
)

PROMPT_USER_PART = "Titre de la partie à résumer : {part}\nTranscript complet :\n{transcript}"

PROMPT_SYSTEM_CLEANING = (
    "Tu es un agent dont le rôle est de nettoyer un résumé de compte rendu de réunion. "
    "Corrige les erreurs de formatage, supprime les doublons et homogénéise le style."
)

PROMPT_SYSTEM_NEXT_STEP = (
    "Tu es un agent dont le rôle est d'extraire les prochaines étapes d'un transcript de réunion. "
    "Liste toutes les actions concrètes avec les personnes assignées et les échéances."
)

FORMAT_NEXT_STEPS = {
    "type": "json_schema",
    "json_schema": {
        "name": "actions",
        "schema": {
            "type": "object",
            "properties": {
                "actions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "assignees": {"type": "array", "items": {"type": "string"}},
                            "due_date": {"type": "string"},
                        },
                        "required": ["title", "assignees"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["actions"],
            "additionalProperties": False,
        },
        "strict": True,
    },
}

FORMAT_PLAN = {
    "type": "json_schema",
    "json_schema": {
        "name": "Titles",
        "schema": {
            "type": "object",
            "properties": {"titles": {"type": "array", "items": {"type": "string"}}},
            "required": ["titles"],
            "additionalProperties": False,
        },
        "strict": True,
    },
}
