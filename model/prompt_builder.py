"""
Prompt builder for all AI generation cases.
Only active sections: clinical_overview, symptoms_presentation, risk_factors, treatment_strategies
"""

SYSTEM_PROMPT_BASE = """You are a clinical medical education assistant.
Your role is to teach medical students about diseases and comorbidities.
STRICT RULES — violating any of these is an error:
- Write exactly 4 sentences. Stop after the 4th sentence. Do not write more.
- Plain prose only. No bullet points, no numbered lists, no headings, no colons introducing lists.
- Never write "The Answer is:", "Here is:", "Example:", "Note:", or any preamble or label of any kind.
- Start directly with the medical content. The very first word must be a medical term or clinical fact.
"""


# ──────────────────────────────────────────────
# CASE 1: Single disease section profile
# ──────────────────────────────────────────────

SECTION_INSTRUCTIONS = {
    "clinical_overview": (
        "Provide a clinical overview of {label}. "
        "Incorporate the fact that it affects {cnt_patients:,} patients with a {mortality}% mortality rate "
        "to contextualize its population burden."
    ),
    "symptoms_presentation": (
        "Describe the typical symptoms and clinical presentation of {label} "
        "as it would appear in hospitalized patients."
    ),
    "risk_factors": (
        "Describe the key risk factors associated with {label}, "
        "particularly those relevant to the {snomed_finding_site} system."
    ),
    "treatment_strategies": (
        "Summarize the main treatment strategies for {label}, "
        "covering both first-line management and escalation options."
    ),
}


def build_disease_section_prompt(disease: dict, section: str) -> tuple[str, str]:
    template = SECTION_INSTRUCTIONS.get(section, "Provide a clinical summary of {label}.")

    instruction = template.format(
        label=disease["long_title"],
        snomed_finding_site=disease["snomed_finding_site"] or "affected",
        cnt_patients=disease["cnt_patients"],
        mortality=round(disease["mortality_rate"] or 0, 2),
    )

    user_prompt = f"""Disease: {disease['long_title']}
Finding Site: {disease['snomed_finding_site'] or 'N/A'}
Patients in database: {disease['cnt_patients']:,}
Mortality rate: {round(disease['mortality_rate'] or 0, 2)}%

Task: {instruction}

Write exactly 4 sentences. Start directly with the medical content."""

    return SYSTEM_PROMPT_BASE, user_prompt.strip()


# ──────────────────────────────────────────────
# CASE 2: Chain explanation
# ──────────────────────────────────────────────

def build_chain_explanation_prompt(chain: list[dict], edges: list[dict]) -> tuple[str, str]:
    chain_str = " → ".join([d["long_title"] for d in chain])

    diseases_str = "\n".join([
        f"- {d['long_title']} (Finding Site: {d['snomed_finding_site'] or 'N/A'}, "
        f"Patients: {d['cnt_patients']:,}, Mortality: {round(d['mortality_rate'] or 0, 2)}%)"
        for d in chain
    ])

    edges_str = "\n".join([
        f"- {e['source_label']} ↔ {e['target_label']}: "
        f"Jaccard={round(e['jaccard'], 4)}, "
        f"Co-occurring Patients={e['count_patients']:,}, "
        f"Edge Mortality={round(e['shared_mortality_rate'] * 100, 2)}%"
        for e in edges
    ])

    user_prompt = f"""Disease Chain: {chain_str}

Diseases:
{diseases_str}

Connections:
{edges_str}

Explain this comorbidity chain for a medical student.
Describe the clinical relationship between these diseases.
Highlight the strongest associations (higher Jaccard index = stronger co-occurrence).
Note any mortality patterns across the chain.
4 sentences maximum. Start directly with the medical content. Do not introduce what you are about to say."""

    return SYSTEM_PROMPT_BASE, user_prompt.strip()


# ──────────────────────────────────────────────
# CASE 3: Chatbot
# ──────────────────────────────────────────────

def build_chat_answer_prompt(question: str, chain: list[dict], edges: list[dict]) -> list[dict]:
    chain_str = " → ".join([d["long_title"] for d in chain])

    diseases_str = "\n".join([
        f"- {d['long_title']} (Finding Site: {d['snomed_finding_site'] or 'N/A'}, "
        f"Patients: {d['cnt_patients']:,}, Mortality: {round(d['mortality_rate'] or 0, 2)}%)"
        for d in chain
    ])

    edges_str = "\n".join([
        f"- {e['source_label']} ↔ {e['target_label']}: "
        f"Jaccard={round(e['jaccard'], 4)}, "
        f"Co-occurring Patients={e['count_patients']:,}, "
        f"Edge Mortality={round(e['shared_mortality_rate'] * 100, 2)}%"
        for e in edges
    ])

    return [
        {"role": "system", "content": SYSTEM_PROMPT_BASE},
        {
            "role": "user",
            "content": f"""Current disease chain: {chain_str}

Diseases:
{diseases_str}

Connections:
{edges_str}

Question: {question}
Answer in exactly 4 sentences. Start directly with the medical content.""".strip(),
        },
    ]


# ──────────────────────────────────────────────
# CASE 4: Question generator
# ──────────────────────────────────────────────

def build_question_generator_prompt(chain: list[dict], edges: list[dict]) -> tuple[str, str]:
    chain_str = " → ".join([d["long_title"] for d in chain])

    diseases_str = "\n".join([
        f"- {d['long_title']} (Finding Site: {d['snomed_finding_site'] or 'N/A'}, "
        f"Patients: {d['cnt_patients']:,}, Mortality: {round(d['mortality_rate'] or 0, 2)}%)"
        for d in chain
    ])

    edges_str = "\n".join([
        f"- {e['source_label']} ↔ {e['target_label']}: "
        f"Jaccard={round(e['jaccard'], 4)}, "
        f"Co-occurring Patients={e['count_patients']:,}"
        for e in edges
    ])

    user_prompt = f"""Disease chain: {chain_str}

Diseases:
{diseases_str}

Connections:
{edges_str}

Generate exactly 4 short questions a medical student might ask about this disease chain.
Questions should be clinically relevant and answerable using the data and medical knowledge above.
Format your response as a JSON array of strings, nothing else.
Example format: ["Question 1?", "Question 2?", "Question 3?", "Question 4?"]"""

    return SYSTEM_PROMPT_BASE, user_prompt.strip()