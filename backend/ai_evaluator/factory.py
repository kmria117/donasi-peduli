import os
from ai_evaluator.evaluator import IAIEvaluator, MockAIEvaluator

def build_evaluator() -> IAIEvaluator:
    key = os.getenv("ANTHROPIC_API_KEY")
    if os.getenv("AI_PROVIDER", "mock") == "anthropic" and key:
        from ai_evaluator.anthropic_evaluator import AnthropicEvaluator
        return AnthropicEvaluator(key, os.getenv("AI_MODEL", "claude-haiku-5-5"))
    return MockAIEvaluator()
