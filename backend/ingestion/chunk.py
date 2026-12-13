"""Split clean text into small, overlapping chunks.

Why small: you can't search a whole 50-page document at once. Small pieces make search
precise. Why overlap: so an idea that sits on the boundary isn't cut in half.

Size note: our local embedding model (all-MiniLM-L6-v2) reads about 200 words at a time,
so we keep chunks around 180 words. If you later switch to a bigger embedding model, you
can raise `chunk_words`.
"""


def chunk_text(text: str, chunk_words: int = 180, overlap: int = 30) -> list[str]:
    """Break text into pieces of ~chunk_words words, each overlapping the last a little."""
    words = text.split()
    if not words:
        return []
    if len(words) <= chunk_words:
        return [text.strip()]

    step = chunk_words - overlap          # how far we move the window each time
    chunks: list[str] = []
    for start in range(0, len(words), step):
        piece = words[start:start + chunk_words]
        chunks.append(" ".join(piece))
        if start + chunk_words >= len(words):
            break                          # we've reached the end; stop
    return chunks
