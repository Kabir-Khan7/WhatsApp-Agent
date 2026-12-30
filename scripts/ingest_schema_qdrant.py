import uuid
from pathlib import Path

import yaml
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from qdrant_client import QdrantClient, models

from app.config import get_settings

COLLECTION_NAME = "mis_schema_catalog"
EMBED_MODEL = "models/gemini-embedding-001"
EMBED_DIM = 768


def build_doc_text(item: dict) -> str:
    cols = ", ".join(str(c) for c in item.get("key_columns", []))
    return (
        f"Object: {item['object']} ({item['object_type']})\n"
        f"Domain: {item['domain']}\n"
        f"Description: {item['description']}\n"
        f"Key Columns: {cols}\n"
        f"Notes: {item.get('notes', '')}"
    )


def main() -> None:
    cfg = get_settings()
    catalog_path = Path("config") / "semantic_catalog.yaml"
    catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
    objects = catalog["objects"]

    docs = [build_doc_text(item) for item in objects]
    avg_len = sum(len(d.split()) for d in docs) / max(len(docs), 1)

    print(f"EMBEDDING    | count={len(docs)} | model={EMBED_MODEL} | dim={EMBED_DIM}")
    embedder = GoogleGenerativeAIEmbeddings(
        model=EMBED_MODEL,
        google_api_key=cfg.gemini_api_key,
        task_type="retrieval_document",
        output_dimensionality=EMBED_DIM,
    )
    dense_vectors = embedder.embed_documents(docs)

    client = QdrantClient(url=cfg.qdrant_url)
    if client.collection_exists(COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config={
            "dense": models.VectorParams(
                size=EMBED_DIM,
                distance=models.Distance.COSINE,
            ),
        },
        sparse_vectors_config={
            "bm25": models.SparseVectorParams(
                modifier=models.Modifier.IDF,
            ),
        },
    )

    for field in ("domain", "min_role", "object_type"):
        client.create_payload_index(
            collection_name=COLLECTION_NAME,
            field_name=field,
            field_schema=models.PayloadSchemaType.KEYWORD,
        )

    points = []
    for item, doc_text, dense_vec in zip(objects, docs, dense_vectors):
        point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, item["object"]))
        payload = {
            "object": item["object"],
            "object_type": item["object_type"],
            "domain": item["domain"],
            "min_role": item["min_role"],
            "row_count": item.get("row_count", 0),
            "description": item["description"],
            "key_columns": item.get("key_columns", []),
            "notes": item.get("notes", ""),
            "doc_text": doc_text,
        }
        points.append(
            models.PointStruct(
                id=point_id,
                payload=payload,
                vector={
                    "dense": dense_vec,
                    "bm25": models.Document(
                        text=doc_text,
                        model="Qdrant/bm25",
                        options={"avg_len": avg_len},
                    ),
                },
            )
        )

    client.upsert(collection_name=COLLECTION_NAME, points=points, wait=True)
    info = client.get_collection(COLLECTION_NAME)
    print(f"INGESTED OK  | collection={COLLECTION_NAME} | points={info.points_count}")
    print(f"AVG DOC LEN  | {avg_len:.1f} words | status={info.status}")


if __name__ == "__main__":
    main()
