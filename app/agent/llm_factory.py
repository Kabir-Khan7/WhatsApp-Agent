import logging
from langchain_core.language_models.chat_models import BaseChatModel

from app.config import get_settings

logger = logging.getLogger(__name__)

# Convenience presets so you can switch with just LLM_PROVIDER in .env
DEFAULT_MODELS = {
    "gemini": "gemini-2.5-flash",
    "ollama": "qwen2.5:7b-instruct",
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-4o-mini",
    "openai_compat": "",
}

DEFAULT_BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
}


def build_chat_model(
    provider: str | None = None,
    model: str | None = None,
) -> BaseChatModel:
    """
    Create a LangChain chat model from .env settings (or explicit overrides).
    Supported providers: gemini | ollama | groq | openai | openai_compat
    """
    cfg = get_settings()
    selected_provider = (provider or cfg.llm_provider or "gemini").strip().lower()
    selected_model = (model or cfg.llm_model or DEFAULT_MODELS.get(selected_provider, "")).strip()

    if selected_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        chosen = selected_model or cfg.gemini_model
        logger.info("LLM switcher -> provider=gemini model=%s", chosen)
        # gemini-2.5-flash uses fixed sampling defaults, so omit temperature to silence warnings
        return ChatGoogleGenerativeAI(
            model=chosen,
            google_api_key=cfg.gemini_api_key,
        )

    if selected_provider == "ollama":
        try:
            from langchain_ollama import ChatOllama
        except ImportError as exc:
            raise RuntimeError(
                "Install Ollama support with: uv add langchain-ollama"
            ) from exc

        logger.info("LLM switcher -> provider=ollama model=%s url=%s", selected_model, cfg.ollama_base_url)
        return ChatOllama(
            model=selected_model,
            base_url=cfg.ollama_base_url,
            temperature=0,
        )

    if selected_provider in ("groq", "openai", "openai_compat"):
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:
            raise RuntimeError(
                "Install OpenAI-compatible support with: uv add langchain-openai"
            ) from exc

        base_url = cfg.llm_base_url or DEFAULT_BASE_URLS.get(selected_provider)
        api_key = cfg.llm_api_key or "not-needed"  # local vLLM / LM Studio ignore key
        if not selected_model:
            raise ValueError(f"Set LLM_MODEL in .env when using LLM_PROVIDER={selected_provider}")
        if selected_provider == "openai_compat" and not base_url:
            raise ValueError("Set LLM_BASE_URL in .env when using LLM_PROVIDER=openai_compat")

        logger.info("LLM switcher -> provider=%s model=%s base_url=%s", selected_provider, selected_model, base_url)
        return ChatOpenAI(
            model=selected_model,
            api_key=api_key,
            base_url=base_url,
            temperature=0,
        )

    raise ValueError(
        f"Unsupported LLM_PROVIDER='{selected_provider}'. "
        "Choose one of: gemini, ollama, groq, openai, openai_compat"
    )
