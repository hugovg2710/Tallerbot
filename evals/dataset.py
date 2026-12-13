"""The labelled set: one JSON object per line, written by hand and decided by the user."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from tallerbot.domain.enums import Intent, Urgency

DATASET_PATH = Path(__file__).parent / "data" / "classification.jsonl"

Category = Literal["normal", "coloquial", "ambiguo", "peligro", "adversarial", "fuera_de_ambito"]


class LabelledMessage(BaseModel):
    """A synthetic customer message with the intent and urgency it should get."""

    model_config = ConfigDict(frozen=True)

    id: str
    text: str
    intent: Intent
    urgency: Urgency
    tags: list[Category] = Field(min_length=1, max_length=1)
    split: Literal["dev", "holdout"]

    @property
    def category(self) -> Category:
        """The only category of the message."""
        return self.tags[0]


def load_dataset(path: Path = DATASET_PATH) -> list[LabelledMessage]:
    """Read and validate every line of the labelled set."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [LabelledMessage.model_validate_json(line) for line in lines if line.strip()]
