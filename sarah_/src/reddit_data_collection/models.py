from pydantic import BaseModel
from typing import Literal


class PostRelevance(BaseModel):
    is_relevant: bool
    confidence: Literal["High", "Medium", "Low"]
