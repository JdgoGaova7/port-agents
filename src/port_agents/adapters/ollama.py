import httpx


class OllamaLLM:
    def __init__(self, model: str = "qwen3:4b-instruct", url: str = "http://localhost:11434", num_ctx: int = 8192,
                 temperature: float = 0.0, max_tokens: int = 2048):
        self.name = model
        self.url = url
        # a small model can loop inside a JSON list until the context is full; cap the reply
        self.options = {"num_ctx": num_ctx, "temperature": temperature, "num_predict": max_tokens}
        self.client = httpx.Client(timeout=600)

    def chat(self, messages: list[dict], schema: dict | None = None, temperature: float | None = None) -> str:
        options = self.options if temperature is None else {**self.options, "temperature": temperature}
        body = {"model": self.name, "messages": messages, "stream": False, "think": False, "options": options}
        if schema:
            body["format"] = schema
        resp = self.client.post(f"{self.url}/api/chat", json=body)
        resp.raise_for_status()
        return resp.json()["message"]["content"]
