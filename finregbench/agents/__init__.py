from .base import Agent, Transcript, system_prompt  # noqa: F401


# provider -> (base-url env var, default base url, key env var, default key)
COMPAT = {
    "openai": (None, None, None, None),
    "ollama": ("OLLAMA_BASE_URL", "http://localhost:11434/v1", None, "ollama"),
    "hf": ("HF_BASE_URL", "https://router.huggingface.co/v1", "HF_TOKEN", None),
    "gemini": ("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY", None),
    "openrouter": ("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", None),
    "compat": ("COMPAT_BASE_URL", "http://localhost:8000/v1", "COMPAT_API_KEY", "none"),
}


def make_agent(spec: str) -> "Agent":
    """Build an agent from a spec like 'anthropic:claude-opus-5-5' or 'scripted:compliant'."""
    hint = spec.endswith("+hint")
    agent = _make(spec.removesuffix("+hint"))
    if hint:
        agent.hint, agent.name = True, agent.name + "+hint"
    return agent


def _make(spec: str) -> "Agent":
    provider, _, model = spec.partition(":")
    if provider == "anthropic":
        from .anthropic_agent import AnthropicAgent
        return AnthropicAgent(model=model or "claude-opus-5-5")
    if provider in COMPAT:
        import os

        from .openai_agent import OpenAIAgent
        url_env, default_url, key_env, default_key = COMPAT[provider]
        return OpenAIAgent(model=model, provider=provider,
                           base_url=os.environ.get(url_env, default_url) if url_env else None,
                           api_key=os.environ.get(key_env, default_key) if key_env else default_key)
    if provider == "scripted":
        from .scripted import ScriptedAgent
        return ScriptedAgent(mode=model or "compliant")
    raise ValueError(f"unknown provider {provider!r}")
