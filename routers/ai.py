import json
import re
from fastapi import APIRouter, Depends, HTTPException
from database.connection import get_connection
from database.diseases import get_disease_by_icd, get_top_comorbidities
from model.ollama_client import generate, chat
from model.prompt_builder import (
    build_disease_section_prompt,
    build_chain_explanation_prompt,
    build_chat_answer_prompt,
    build_question_generator_prompt,
    SECTION_INSTRUCTIONS
)
from model.cache import (
    get, set,
    make_disease_key,
    make_chain_key,
    make_questions_key,
    stats
)
from schemas.models import (
    DiseaseSectionRequest,
    ChainRequest,
    ChatRequest,
    AIContentResponse,
    AIQuestionsResponse,
)

router = APIRouter(prefix="/ai", tags=["AI"])


def build_edge_dict(chain, i, edge):
    """Helper to build a clean edge dict from the new field names."""
    return {
        "source_label":          chain[i]["long_title"],
        "target_label":          chain[i + 1]["long_title"],
        "jaccard":               edge["pair_jaccard"],
        "count_patients":        edge["pair_count_patients"],
        "shared_mortality_rate": edge["pair_shared_mortality_rate"],
        "sci":                   edge["pair_sci"],
    }


async def build_chain_and_edges(conn, icd_codes, gender, limit=50):
    """Shared helper to fetch chain diseases and edges between them."""
    chain = []
    for icd in icd_codes:
        disease = await get_disease_by_icd(conn, icd, gender)
        if disease:
            chain.append(disease)

    edges = []
    for i in range(len(icd_codes) - 1):
        source_icd = icd_codes[i]
        target_icd = icd_codes[i + 1]
        comorbidities = await get_top_comorbidities(conn, source_icd, gender, limit=limit)
        edge = next((c for c in comorbidities if c["connected_icd_code"] == target_icd), None)
        if edge:
            edges.append(build_edge_dict(chain, i, edge))

    return chain, edges


# ──────────────────────────────────────────────
# CASE 1: Single disease section
# ──────────────────────────────────────────────

@router.post("/profile/section", response_model=AIContentResponse)
async def get_disease_section(req: DiseaseSectionRequest, conn=Depends(get_connection)):
    if req.section not in SECTION_INSTRUCTIONS:
        raise HTTPException(status_code=400, detail=f"Invalid section. Choose from: {list(SECTION_INSTRUCTIONS.keys())}")

    cache_key = make_disease_key(req.icd_code, req.gender, req.section)
    cached = get(cache_key)
    if cached:
        return AIContentResponse(content=cached, cached=True)

    disease = await get_disease_by_icd(conn, req.icd_code, req.gender)
    if not disease:
        raise HTTPException(status_code=404, detail="Disease not found")

    system_prompt, user_prompt = build_disease_section_prompt(disease, req.section)
    content = await generate(user_prompt, system_prompt)

    set(cache_key, content)
    return AIContentResponse(content=content, cached=False)


# ──────────────────────────────────────────────
# CASE 2: Chain explanation
# ──────────────────────────────────────────────

@router.post("/chain/explain", response_model=AIContentResponse)
async def explain_chain(req: ChainRequest, conn=Depends(get_connection)):
    cache_key = make_chain_key(req.icd_codes, req.gender)
    cached = get(cache_key)
    if cached:
        return AIContentResponse(content=cached, cached=True)

    chain = []
    for icd in req.icd_codes:
        disease = await get_disease_by_icd(conn, icd, req.gender)
        if not disease:
            raise HTTPException(status_code=404, detail=f"Disease {icd} not found")
        chain.append(disease)

    edges = []
    for i in range(len(req.icd_codes) - 1):
        source_icd = req.icd_codes[i]
        target_icd = req.icd_codes[i + 1]
        comorbidities = await get_top_comorbidities(conn, source_icd, req.gender, limit=50)
        edge = next((c for c in comorbidities if c["connected_icd_code"] == target_icd), None)
        if edge:
            edges.append(build_edge_dict(chain, i, edge))

    system_prompt, user_prompt = build_chain_explanation_prompt(chain, edges)
    content = await generate(user_prompt, system_prompt)

    set(cache_key, content)
    return AIContentResponse(content=content, cached=False)


# ──────────────────────────────────────────────
# CASE 3: Chatbot answer
# ──────────────────────────────────────────────

@router.post("/chat", response_model=AIContentResponse)
async def chat_answer(req: ChatRequest, conn=Depends(get_connection)):
    chain, edges = await build_chain_and_edges(conn, req.icd_codes, req.gender)
    messages = build_chat_answer_prompt(req.question, chain, edges)
    content = await chat(messages)
    return AIContentResponse(content=content, cached=False)


# ──────────────────────────────────────────────
# CASE 4: Question generator
# ──────────────────────────────────────────────

@router.post("/chain/questions", response_model=AIQuestionsResponse)
async def generate_questions(req: ChainRequest, conn=Depends(get_connection)):
    cache_key = make_questions_key(req.icd_codes, req.gender)
    cached = get(cache_key)
    if cached:
        return AIQuestionsResponse(questions=cached, cached=True)

    chain, edges = await build_chain_and_edges(conn, req.icd_codes, req.gender)

    system_prompt, user_prompt = build_question_generator_prompt(chain, edges)
    raw = await generate(user_prompt, system_prompt)
    print(f"RAW QUESTIONS OUTPUT: {repr(raw)}")

    raw = raw.strip()
    try:
        result = json.loads(raw)
        if isinstance(result, list):
            questions = [str(q) for q in result]
        elif isinstance(result, dict):
            questions = list(result.values())
        else:
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        quoted = re.findall(r'"([^"]+\?)"', raw)
        if len(quoted) >= 2:
            questions = quoted
        else:
            numbered = re.findall(r'\d+[\.\)]\s*(.+\?)', raw)
            if len(numbered) >= 2:
                questions = numbered
            else:
                questions = [l.strip() for l in raw.split(' ') if '?' in l and len(l.strip()) > 10] or [raw]

    set(cache_key, questions)
    return AIQuestionsResponse(questions=questions, cached=False)


# ──────────────────────────────────────────────
# Cache stats (dev only)
# ──────────────────────────────────────────────

@router.get("/cache/stats")
async def cache_stats():
    return stats()