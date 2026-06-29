import httpx
from config import get_settings

settings = get_settings()

# ──────────────────────────────────────────────
# Stop tokens
# ──────────────────────────────────────────────

# For single disease sections (4 sentences)
STOP_SECTION = ["{", "1.", "2.", "5.", "6.", "\n\n", "Note:", "In conclusion", "In summary", "Overall,"]

# For chain explanation (6 sentences)
STOP_CHAIN = ["7.", "8.", "\n\n", "Note:", "In conclusion", "In summary", "Overall,"]

# For chatbot (4 sentences)
STOP_CHAT = STOP_SECTION


# ──────────────────────────────────────────────
# Core generate
# ──────────────────────────────────────────────

async def generate(
    prompt: str,
    system_prompt: str = None,
    temperature: float = 0.3,
    num_predict: int = 280,
    stop: list[str] = None,
) -> str:
    """
    Send a prompt to Ollama and return the response text.
    """
    options = {
        "temperature": temperature,
        "num_predict": num_predict,
    }
    if stop:
        options["stop"] = stop

    payload = {
        "model": settings.OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": options,
    }

    if system_prompt:
        payload["system"] = system_prompt

    async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT) as client:
        response = await client.post(
            f"{settings.OLLAMA_BASE_URL}/api/generate",
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("response", "").strip()


# ──────────────────────────────────────────────
# Core chat
# ──────────────────────────────────────────────

async def chat(
    messages: list[dict],
    temperature: float = 0.3,
    num_predict: int = 280,
    stop: list[str] = None,
) -> str:
    """
    Multi-turn chat with Ollama. Used for the chatbot endpoint.
    messages format: [{"role": "user/assistant/system", "content": "..."}]
    """
    options = {
        "temperature": temperature,
        "num_predict": num_predict,
    }
    if stop:
        options["stop"] = stop

    payload = {
        "model": settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": options,
    }

    async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT) as client:
        response = await client.post(
            f"{settings.OLLAMA_BASE_URL}/api/chat",
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        return data.get("message", {}).get("content", "").strip()


# ──────────────────────────────────────────────
# Named wrappers per use case
# ──────────────────────────────────────────────

async def generate_section(prompt: str, system_prompt: str) -> str:
    """Single disease profile section — 4 sentences."""
    return await generate(
        prompt=prompt,
        system_prompt=system_prompt,
        num_predict=280,
        stop=STOP_SECTION,
    )


async def generate_chain(prompt: str, system_prompt: str) -> str:
    """Comorbidity chain explanation — 6 sentences."""
    return await generate(
        prompt=prompt,
        system_prompt=system_prompt,
        num_predict=420,
        stop=STOP_CHAIN,
    )


async def generate_chat(messages: list[dict]) -> str:
    """Chatbot answer — 4 sentences."""
    return await chat(
        messages=messages,
        num_predict=280,
        stop=STOP_CHAT,
    )