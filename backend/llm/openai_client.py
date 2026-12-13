"""One place to talk to the AI.

- `chat(...)`  -> sends messages to the LLM (Groq) and returns its text reply.
- `embed(...)` -> turns text into vectors, LOCALLY and FREE (no API, no key).

We use the OpenAI SDK but point it at Groq's free address, so the code stays standard
and we could switch providers later by changing only the settings.
"""
from openai import OpenAI
from chromadb.utils import embedding_functions

from backend.config import settings

# Groq speaks the same "OpenAI language" — we only change the address + key.
client = OpenAI(
    base_url=settings.groq_base_url,
    api_key=settings.groq_api_key,
)


def chat(messages, model=None):
    """Send a list of messages to the LLM and return the reply text.

    `messages` looks like: [{"role": "user", "content": "your question"}]
    """
    response = client.chat.completions.create(
        model=model or settings.llm_model,
        messages=messages,
    )
    return response.choices[0].message.content


# Embeddings run on YOUR machine, for free. The first call downloads a small model once.
_embedder = embedding_functions.DefaultEmbeddingFunction()


def embed(texts):
    """Turn a list of texts into a list of vectors (numbers that capture meaning)."""
    return _embedder(texts)
