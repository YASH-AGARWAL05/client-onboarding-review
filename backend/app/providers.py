"""Small provider interfaces. No credentials means no model calls."""

import os
from typing import Protocol

from openai import OpenAI

EMBEDDING_DIMENSIONS = 1536


class EmbeddingProvider(Protocol):
    name: str
    model: str

    def embed(self, text: str) -> list[float]: ...


class GenerationProvider(Protocol):
    name: str
    model: str

    def generate(self, instructions: str, prompt: str) -> str: ...


class OpenAIEmbeddingProvider:
    name = "openai"

    def __init__(self) -> None:
        self.model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
        self.client = OpenAI(timeout=20.0, max_retries=1)

    def embed(self, text: str) -> list[float]:
        response = self.client.embeddings.create(
            model=self.model, input=text, dimensions=EMBEDDING_DIMENSIONS,
            encoding_format="float",
        )
        vector = response.data[0].embedding
        if len(vector) != EMBEDDING_DIMENSIONS:
            raise ValueError("Embedding provider returned unexpected dimensions")
        return vector


class OpenAIGenerationProvider:
    name = "openai"

    def __init__(self) -> None:
        self.model = os.getenv("OPENAI_GENERATION_MODEL", "gpt-5.4-mini")
        self.client = OpenAI(timeout=30.0, max_retries=1)

    def generate(self, instructions: str, prompt: str) -> str:
        response = self.client.responses.create(
            model=self.model, instructions=instructions, input=prompt,
            max_output_tokens=1400, store=False,
            text={"format": {"type": "json_object"}},
        )
        return response.output_text


def embedding_provider() -> EmbeddingProvider | None:
    return OpenAIEmbeddingProvider() if os.getenv("OPENAI_API_KEY") else None


def generation_provider() -> GenerationProvider | None:
    return OpenAIGenerationProvider() if os.getenv("OPENAI_API_KEY") else None
