"""Long-term memory: a small wrapper around ChromaDB."""

import hashlib
import logging

from . import config

log = logging.getLogger(__name__)

COLLECTION_NAME = "memory_collection"


class MemoryStore:
    """Saves short facts and finds them again by meaning.

    `collection` and `embed` can be passed in, so tests use fakes and never
    load ChromaDB or the embedding model.
    """

    def __init__(self, collection=None, embed=None, n_results=config.MEMORY_RESULTS):
        self._collection = collection
        self._embed = embed
        self.n_results = n_results

    def _get_collection(self):
        if self._collection is None:
            import chromadb

            client = chromadb.PersistentClient(path=str(config.MEMORY_PATH))
            self._collection = client.get_or_create_collection(name=COLLECTION_NAME)
        return self._collection

    def _get_embed(self):
        if self._embed is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(config.EMBEDDING_MODEL, device=config.EMBEDDING_DEVICE)
            self._embed = lambda text: model.encode(text).tolist()
        return self._embed

    def add(self, memory):
        text = str(memory).strip()

        if not text:
            return "Error: there is nothing to remember."

        # The id comes from the text, so saving the same fact twice is harmless.
        memory_id = hashlib.sha256(text.lower().encode("utf-8")).hexdigest()

        self._get_collection().upsert(
            ids=[memory_id],
            documents=[text],
            embeddings=[self._get_embed()(text)],
        )

        log.info("memory saved")
        return "Memory saved."

    def search(self, query):
        collection = self._get_collection()
        total = collection.count()

        if total == 0:
            return "No memories stored."

        results = collection.query(
            query_embeddings=[self._get_embed()(str(query))],
            n_results=min(self.n_results, total),
        )

        documents = results["documents"][0]

        if not documents:
            return "No matching memories."

        return "\n".join(f"- {document}" for document in documents)
