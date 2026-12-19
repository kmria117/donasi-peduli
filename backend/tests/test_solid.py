import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ai_evaluator.evaluator import IAIEvaluator, MockAIEvaluator, GradingSummary
from business_logic import service as svc


class AlternativeEvaluator(IAIEvaluator):
    def evaluate(self, data: dict) -> GradingSummary:
        return GradingSummary(
            grade="B",
            similarity_score=0.8,
            notes="Evaluator alternatif berhasil."
        )

def test_evaluator_dapat_diganti(monkeypatch):
    monkeypatch.setattr(svc, "as_dict", lambda recipient: {
        "name": "Penerima Uji",
        "location": "Makassar",
        "contact": "08123456789",
        "need_type": "Pendidikan",
        "note": "Membutuhkan bantuan"
    })

    recipient = object()

    evaluators = [
        MockAIEvaluator(),
        AlternativeEvaluator()
    ]

    for evaluator in evaluators:
        service = svc.RecipientEvaluationService(evaluator)
        result = service.evaluate(recipient)

        assert isinstance(result, dict)
        assert result["grade"] in ["A", "B", "C", "D"]
        assert 0 <= result["similarity_score"] <= 1
        assert isinstance(result["notes"], str)
        assert result["from_fallback"] is False


def test_service_menggunakan_interface():
    service = svc.RecipientEvaluationService(AlternativeEvaluator())

    assert isinstance(service.evaluator, IAIEvaluator)


import pytest
from pydantic import ValidationError


class InvalidEvaluator(IAIEvaluator):
    def evaluate(self, data: dict):
        return {
            "grade": "Z",
            "similarity_score": 1.5,
            "notes": "Output tidak valid"
        }



def test_output_evaluator_tidak_valid_ditolak(monkeypatch):
    monkeypatch.setattr(svc, "as_dict", lambda recipient: {
        "name": "Penerima Uji",
        "location": "Makassar",
        "contact": "08123456789",
        "need_type": "Pendidikan",
        "note": "Membutuhkan bantuan"
    })

    service = svc.RecipientEvaluationService(InvalidEvaluator())
    recipient = object()

    with pytest.raises(ValidationError):
        service.evaluate(recipient)

