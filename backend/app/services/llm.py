"""OpenAI-compatible LLM and embedding helpers."""

from __future__ import annotations

from typing import Optional

from openai import AsyncOpenAI

from app.config import settings

_client: Optional[AsyncOpenAI] = None


def get_llm_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY or "missing",
            base_url=settings.OPENAI_BASE_URL,
        )
    return _client


async def chat_completion(
    *,
    system: str,
    user: str,
    temperature: float = 0.2,
    json_mode: bool = False,
) -> str:
    client = get_llm_client()
    kwargs: dict = {
        "model": settings.LLM_MODEL,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    response = await client.chat.completions.create(**kwargs)
    return (response.choices[0].message.content or "").strip()


async def embed_texts(texts: list[str]) -> list[list[float]]:
    client = get_llm_client()
    response = await client.embeddings.create(
        model=settings.EMBEDDING_MODEL,
        input=texts,
    )
    # Preserve order by index
    ordered = sorted(response.data, key=lambda d: d.index)
    return [list(d.embedding) for d in ordered]


async def translate_text(text: str, target_lang: str) -> str:
    if not text or not target_lang or target_lang.lower() in {"en", "english"}:
        return text
    system_prompt = (
        f"You are a professional medical translator. Translate the given medical text "
        f"into the target language: {target_lang}. Keep formatting, list tags, and numbers intact. "
        f"Do not add any explanation or intro text, just return the translated text."
    )
    return await chat_completion(system=system_prompt, user=text, temperature=0.0)
