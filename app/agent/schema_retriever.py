from dataclasses import dataclass
from typing import Sequence

from langchain_google_genai import GoogleGenerativeAIEmbeddings
from qdrant_client import QdrantClient, models

from app.config import get_settings

COLLECTION_NAME = "mis_schema_catalog"
EMBED_MODEL = "models/gemini-embedding-001"
EMBED_DIM = 768

ROLE_HIERARCHY: dict[str, list[str]] = {
    "viewer": ["viewer"],
    "lead": ["viewer", "lead"],
    "admin": ["viewer", "lead", "admin"],
}


@dataclass
class SchemaHit:
    object_name: str
    object_type: str
    domain: str
    min_role: str
    score: float
    doc_text: str
    key_columns: list[str]
    notes: str


class SchemaRetriever:
    """Hybrid dense + BM25 Qdrant retriever with RBAC and domain payload filters."""

    def __init__(self) -> None:
        cfg = get_settings()
        self.client = QdrantClient(url=cfg.qdrant_url)
        self.embedder = GoogleGenerativeAIEmbeddings(
            model=EMBED_MODEL,
            google_api_key=cfg.gemini_api_key,
            task_type="retrieval_query",
            output_dimensionality=EMBED_DIM,
        )

    def retrieve(
        self,
        query: str,
        *,
        user_role: str = "viewer",
        domains: Sequence[str] | None = None,
        limit: int = 5,
        prefetch_limit: int = 12,
    ) -> list[SchemaHit]:
        allowed_roles = ROLE_HIERARCHY.get(user_role.lower(), ["viewer"])
        must_conditions: list[models.Condition] = [
            models.FieldCondition(
                key="min_role",
                match=models.MatchAny(any=allowed_roles),
            )
        ]
        if domains:
            must_conditions.append(
                models.FieldCondition(
                    key="domain",
                    match=models.MatchAny(any=list(domains)),
                )
            )

        query_filter = models.Filter(must=must_conditions)
        dense_vec = self.embedder.embed_query(query)

        response = self.client.query_points(
            collection_name=COLLECTION_NAME,
            prefetch=[
                models.Prefetch(
                    query=dense_vec,
                    using="dense",
                    filter=query_filter,
                    limit=prefetch_limit,
                ),
                models.Prefetch(
                    query=models.Document(text=query, model="Qdrant/bm25"),
                    using="bm25",
                    filter=query_filter,
                    limit=prefetch_limit,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
            with_payload=True,
        )

        hits: list[SchemaHit] = []
        for pt in response.points:
            p = pt.payload or {}
            hits.append(
                SchemaHit(
                    object_name=str(p.get("object", "")),
                    object_type=str(p.get("object_type", "")),
                    domain=str(p.get("domain", "")),
                    min_role=str(p.get("min_role", "viewer")),
                    score=float(pt.score),
                    doc_text=str(p.get("doc_text", "")),
                    key_columns=list(p.get("key_columns", [])),
                    notes=str(p.get("notes", "")),
                )
            )
        return hits


def format_schema_context(hits: Sequence[SchemaHit]) -> str:
    """Format retrieved schema cards into a compact block for T-SQL generation."""
    if not hits:
        return "No approved schema objects found."
    return "\n\n".join(h.doc_text for h in hits)
