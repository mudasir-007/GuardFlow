"""
providers.py - one place that decides which LLM / embedding model to use.

LLM_PROVIDER=google  -> Gemini   (free key: GOOGLE_API_KEY)      [default]
LLM_PROVIDER=openai  -> OpenAI   (OPENAI_API_KEY; pip install langchain-openai)

If LLM_PROVIDER is unset, it is inferred from whichever API key is present.
Model names come from env vars so you can change them without editing code.
"""

import os


def resolve_provider() -> str:
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    if provider:
        return provider
    if os.getenv("GOOGLE_API_KEY"):
        return "google"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    return "google"


def get_llm():
    """Chat model used by every agent node (deterministic, with timeout/retries)."""
    provider = resolve_provider()

    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            temperature=0,
            timeout=30,
            max_retries=2,
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        kwargs = {}
        effort = os.getenv("OPENAI_REASONING_EFFORT", "none")
        if effort:  # set OPENAI_REASONING_EFFORT= (empty) for non-reasoning models
            kwargs["reasoning_effort"] = effort
        return ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-6-luna"),
            temperature=0,
            timeout=30,
            max_retries=2,
            **kwargs,
        )

    raise ValueError(f"Unknown LLM_PROVIDER '{provider}' (use 'google' or 'openai')")


def get_embeddings():
    """Embedding model used to index and search the knowledge base."""
    provider = resolve_provider()

    if provider == "google":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
        )

    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model="text-embedding-3-small")

    raise ValueError(f"Unknown LLM_PROVIDER '{provider}' (use 'google' or 'openai')")
