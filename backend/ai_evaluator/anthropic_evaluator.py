import json
from ai_evaluator.evaluator import GradingSummary, IAIEvaluator

class AIUnavailableError(ConnectionError):
    # Semua kegagalan AI dijadikan ConnectionError agar ditangani retry, lalu fallback.
    pass

class AnthropicEvaluator(IAIEvaluator):
    PROMPT = ('Nilai kelengkapan data penerima bantuan berikut. Balas HANYA JSON tanpa teks lain '
              'dengan kunci: grade ("A","B","C","D"), similarity_score (0.0 sampai 1.0), '
              'notes (kalimat singkat Bahasa Indonesia).\nData: ')

    def __init__(self, api_key, model="claude-haiku-5-5", timeout=10):
        import anthropic
        self.client = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=0)
        self.model = model
        self._cache = {}

    def evaluate(self, data: dict) -> GradingSummary:
        safe = {k: v for k, v in data.items() if k != "contact"}  # kontak tidak dikirim ke pihak ketiga
        safe["contact_filled"] = bool(str(data.get("contact") or "").strip())
        key = json.dumps(safe, sort_keys=True, default=str)
        if key in self._cache:
            return self._cache[key]
        try:
            msg = self.client.messages.create(model=self.model, max_tokens=300,
                                              messages=[{"role": "user", "content": self.PROMPT + key}])
            text = msg.content[0].text.strip().strip("`")
            if text.startswith("json"):
                text = text[4:]
            result = GradingSummary(**json.loads(text))  # validasi Pydantic
        except Exception as ex:
            raise AIUnavailableError(type(ex).__name__ + ": " + str(ex)) from ex
        self._cache[key] = result
        return result
