from abc import ABC, abstractmethod
from typing import Literal
from pydantic import BaseModel, Field

class GradingSummary(BaseModel):
    grade: Literal["A", "B", "C", "D"]
    similarity_score: float = Field(ge=0.0, le=1.0)
    notes: str

class IAIEvaluator(ABC):
    @abstractmethod
    def evaluate(self, data: dict) -> GradingSummary: ...

class MockAIEvaluator(IAIEvaluator):
    """Menilai kelengkapan data penerima. Hanya saran, bukan keputusan penyaluran."""
    FIELDS = ["name", "location", "contact", "need_type", "note"]
    def evaluate(self, data: dict) -> GradingSummary:
        missing = [f for f in self.FIELDS if not str(data.get(f) or "").strip()]
        score = round((len(self.FIELDS) - len(missing)) / len(self.FIELDS), 2)
        grade = "A" if score >= .9 else "B" if score >= .7 else "C" if score >= .5 else "D"
        notes = "Data lengkap." if not missing else "Belum diisi: " + ", ".join(missing)
        return GradingSummary(grade=grade, similarity_score=score, notes=notes)
