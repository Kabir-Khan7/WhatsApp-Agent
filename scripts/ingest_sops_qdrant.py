import uuid
from pathlib import Path

from langchain_google_genai import GoogleGenerativeAIEmbeddings
from qdrant_client import QdrantClient, models

from app.config import get_settings

COLLECTION_NAME = "mis_knowledge_sops"
EMBED_MODEL = "models/gemini-embedding-001"
EMBED_DIM = 768
SOP_DIR = Path("knowledge") / "sops"


def chunk_markdown(path: Path, max_chars: int = 900) -> list[dict]:
    text = path.read_text(encoding="utf-8").strip()
    sections = [s.strip() for s in text.split("\n## ") if s.strip()]
    chunks: list[dict] = []
    for idx, sec in enumerate(sections):
        if idx > 0 and not sec.startswith("#"):
            sec = "## " + sec
        if len(sec) <= max_chars:
            chunks.append({"source": path.name, "chunk_index": idx, "text": sec})
        else:
            for start in range(0, len(sec), max_chars):
                part = sec[start : start + max_chars].strip()
                if part:
                    chunks.append({"source": path.name, "chunk_index": idx, "text": part})
    return chunks


def main() -> None:
    cfg = get_settings()
    files = sorted(list(SOP_DIR.glob("*.md")) + list(SOP_DIR.glob("*.txt")))
    if not files:
        print(f"NO FILES     | Check {SOP_DIR}")
        return

    chunks: list[dict] = []
    for f in files:
        chunks.extend(chunk_markdown(f))

    docs = [c["text"] for c in chunks]
    avg_len = sum(len(d.split()) for d in docs) / max(len(docs), 1)

    print(f"EMBEDDING    | files={len(files)} | chunks={len(chunks)} | dim={EMBED_DIM}")
    embedder = GoogleGenerativeAIEmbeddings(
        model=EMBED_MODEL,
        google_api_key=cfg.gemini_api_key,
        task_type="retrieval_document",
        output_dimensionality=EMBED_DIM,
    )
    dense_vecs = embedder.embed_documents(docs)

    client = QdrantClient(url=cfg.qdrant_url)
    if client.collection_exists(COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config={
            "dense": models.VectorParams(size=EMBED_DIM, distance=models.Distance.COSINE),
        },
        sparse_vectors_config={
            "bm25": models.SparseVectorParams(modifier=models.Modifier.IDF),
        },
    )

    points = []
    for chunk, vec in zip(chunks, dense_vecs):
        pid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{chunk['source']}:{chunk['chunk_index']}:{chunk['text'][:60]}"))
        points.append(
            models.PointStruct(
                id=pid,
                payload=chunk,
                vector={
                    "dense": vec,
                    "bm25": models.Document(
                        text=chunk["text"],
                        model="Qdrant/bm25",
                        options={"avg_len": avg_len},
                    ),
                },
            )
        )

    client.upsert(collection_name=COLLECTION_NAME, points=points, wait=True)
    info = client.get_collection(COLLECTION_NAME)
    print(f"INGESTED OK  | collection={COLLECTION_NAME} | points={info.points_count} | status={info.status}")


if __name__ == "__main__":
    main()
