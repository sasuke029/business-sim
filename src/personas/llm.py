"""One small interface over the language models the project can use.

Every client has `chat(system, user, seed) -> str` and returns the model's
reply text. Swapping Ollama for Anthropic (or the fake used in tests) changes
nothing else in the code.
"""
import os


class OllamaClient:
    """A model running locally in Ollama (free). Start Ollama first."""

    def __init__(self, model, host="http://localhost:11434", temperature=0.9, timeout=300):
        self.model, self.host = model, host.rstrip("/")
        self.temperature, self.timeout = temperature, timeout
        self.name = f"ollama:{model}"

    def chat(self, system: str, user: str, seed: int = 0) -> str:
        import requests
        try:
            r = requests.post(f"{self.host}/api/chat", timeout=self.timeout, json={
                "model": self.model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "stream": False,
                "format": "json",
                "options": {"temperature": self.temperature, "seed": seed},
            })
        except requests.ConnectionError as e:
            raise RuntimeError(f"Cannot reach Ollama at {self.host}. Is it running? (ollama serve)") from e
        if r.status_code == 404:
            raise RuntimeError(f"Ollama has no model '{self.model}'. Run: ollama pull {self.model}")
        r.raise_for_status()
        return r.json()["message"]["content"]


class AnthropicClient:
    """Claude through the Anthropic API (paid). Needs ANTHROPIC_API_KEY."""

    def __init__(self, model, temperature=0.9, timeout=300, **_):
        import anthropic
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("Set ANTHROPIC_API_KEY to use the anthropic provider")
        self.client = anthropic.Anthropic(timeout=timeout)
        self.model, self.temperature = model, temperature
        self.name = f"anthropic:{model}"

    def chat(self, system: str, user: str, seed: int = 0) -> str:
        msg = self.client.messages.create(model=self.model, max_tokens=800, temperature=self.temperature,
                                          system=system, messages=[{"role": "user", "content": user}])
        return msg.content[0].text


def make_client(cfg: dict, model: str = None):
    provider = cfg.get("provider", "ollama")
    kwargs = dict(model=model or cfg["model"], temperature=cfg.get("temperature", 0.9),
                  timeout=cfg.get("timeout_seconds", 300))
    if provider == "ollama":
        return OllamaClient(host=cfg.get("host", "http://localhost:11434"), **kwargs)
    if provider == "anthropic":
        return AnthropicClient(**kwargs)
    raise ValueError(f"Unknown provider '{provider}'")
