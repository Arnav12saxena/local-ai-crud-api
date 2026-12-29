import httpx


class OllamaError(Exception):
    """Base exception for Ollama integration errors."""


class OllamaConnectionError(OllamaError):
    """Raised when the local Ollama server cannot be reached."""


class OllamaResponseError(OllamaError):
    """Raised when Ollama returns an HTTP error or unexpected payload."""


class OllamaClient:
    """Async HTTP client for a local Ollama instance."""

    def __init__(self, base_url: str, timeout_seconds: float = 120.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def ask(
        self,
        question: str,
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        """Send a chat completion request to Ollama and return the reply text."""
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": question})

        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise OllamaConnectionError(
                f"Could not connect to Ollama at {self.base_url}. "
                "Ensure Ollama is running (`ollama serve`)."
            ) from exc

        if response.status_code >= 400:
            detail = response.text.strip()
            raise OllamaResponseError(
                f"Ollama returned HTTP {response.status_code}: {detail}"
            )

        data = response.json()
        message = data.get("message") or {}
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise OllamaResponseError(
                "Ollama returned an empty or malformed response payload."
            )
        return content.strip()

    async def list_models(self) -> list[str]:
        """Return locally installed Ollama model names."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
        except httpx.RequestError as exc:
            raise OllamaConnectionError(
                f"Could not connect to Ollama at {self.base_url}. "
                "Ensure Ollama is running (`ollama serve`)."
            ) from exc

        if response.status_code >= 400:
            raise OllamaResponseError(
                f"Ollama returned HTTP {response.status_code}: {response.text.strip()}"
            )

        data = response.json()
        models = data.get("models") or []
        return [m["name"] for m in models if isinstance(m, dict) and "name" in m]
