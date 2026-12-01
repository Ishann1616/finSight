from functools import lru_cache
from heapq import nlargest
from itertools import chain, islice
from threading import Lock

from database import SessionLocal
from models.transaction import Transaction

_search_lock = Lock()


@lru_cache(maxsize=1)
def get_embeddings():
    from fastembed import TextEmbedding

    return TextEmbedding("sentence-transformers/all-MiniLM-L6-v2", threads=1)


def search_transactions(query: str, user_id: int, k: int = 5):
    with _search_lock, SessionLocal() as db:
        transactions = (
            db.query(Transaction)
            .filter(Transaction.user_id == user_id)
            .yield_per(64)
        )
        texts = (
            f"{t.date} | {t.merchant} | ₹{t.amount} | {t.category}"
            for t in transactions
        )
        first = next(texts, None)
        if first is None:
            return "No transactions found."

        model = get_embeddings()
        query_vector = next(model.query_embed(query))
        documents = chain([first], texts)
        # FastEmbed normalizes vectors, so their dot product is cosine similarity.
        def scored_documents():
            while batch := list(islice(documents, 64)):
                for text, vector in zip(batch, model.embed(batch, batch_size=16), strict=True):
                    yield float(query_vector @ vector), text

        return "\n".join(text for _, text in nlargest(k, scored_documents()))
