from langchain_google_genai import GoogleGenerativeAIEmbeddings
from qdrant_client import QdrantClient, models

from app.config import get_settings

COLLECTION_NAME = "mis_knowledge_sops"
EMBED_MODEL = "models/gemini-embedding-001"
EMBED_DIM = 768


class SopRetriever:
    """Hybrid dense + BM25 retriever over department SOP markdown files."""

    def __init__(self) -> None:
        cfg = get_settings()
        self.client = QdrantClient(url=cfg.qdrant_url)
        self.embedder = GoogleGenerativeAIEmbeddings(
            model=EMBED_MODEL,
            google_api_key=cfg.gemini_api_key,
            task_type="retrieval_query",
            output_dimensionality=EMBED_DIM,
        )

    def search(self, query: str, limit: int = 3) -> list[dict]:
        if not self.client.collection_exists(COLLECTION_NAME):
            return []
        dense_vec = self.embedder.embed_query(query)
        resp = self.client.query_points(
            collection_name=COLLECTION_NAME,
            prefetch=[
                models.Prefetch(query=dense_vec, using="dense", limit=8),
                models.Prefetch(
                    query=models.Document(text=query, model="Qdrant/bm25"),
                    using="bm25",
                    limit=8,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
            with_payload=True,
        )
        return [
            {
                "source": (pt.payload or {}).get("source", ""),
                "text": (pt.payload or {}).get("text", ""),
                "score": float(pt.score),
            }
            for pt in resp.points
        ]


if __name__ == "__main__":
    r = SopRetriever()
    hits = r.search("how do I export a CSV or track SSV2 requests?")
    print(f"SOP HITS     | {len(hits)}")
    for h in hits[:2]:
        print(f"  [{h['score']:.3f}] {h['source']}: {h['text'][:120]!r}")
