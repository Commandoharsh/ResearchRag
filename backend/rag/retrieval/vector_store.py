import os
from pathlib import Path
from typing import List
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue, Distance, PointStruct, VectorParams
from backend.rag.chunking.chunk import Chunk


def create_qdrant_client(storage_path="data/qdrant", *, url=None, api_key=None, timeout=30.0):
    remote_url = (url or os.getenv("QDRANT_URL", "")).strip()
    if remote_url:
        return QdrantClient(url=remote_url, api_key=api_key or os.getenv("QDRANT_API_KEY") or None, timeout=timeout)
    Path(storage_path).mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=storage_path)


class VectorStore:
    def __init__(self, collection_name="research_documents", vector_size=384,
                 storage_path="data/qdrant", qdrant_url=None, qdrant_api_key=None, timeout=30.0):
        self.collection_name = collection_name
        self.client = create_qdrant_client(storage_path, url=qdrant_url, api_key=qdrant_api_key, timeout=timeout)
        existing = [item.name for item in self.client.get_collections().collections]
        if collection_name not in existing:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    @staticmethod
    def _vector(value):
        return value.tolist() if hasattr(value, "tolist") else list(value)

    def add_chunks(self, chunks: List[Chunk], embeddings):
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks must match number of embeddings.")
        points = [
            PointStruct(
                id=str(uuid5(NAMESPACE_URL, chunk.chunk_id)),
                vector=self._vector(embedding),
                payload={"content": chunk.content, "metadata": chunk.metadata},
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]
        if points:
            self.client.upsert(collection_name=self.collection_name, points=points)

    @staticmethod
    def _scope_filter(user_id=None, workspace_id=None):
        must = []
        if user_id is not None:
            must.append(FieldCondition(key="metadata.user_id", match=MatchValue(value=user_id)))
        if workspace_id is not None:
            must.append(FieldCondition(key="metadata.workspace_id", match=MatchValue(value=workspace_id)))
        return Filter(must=must) if must else None

    def search(self, query_embedding, limit=5, user_id=None, workspace_id=None):
        if limit <= 0:
            return []
        result = self.client.query_points(
            collection_name=self.collection_name, query=self._vector(query_embedding),
            query_filter=self._scope_filter(user_id, workspace_id), limit=limit,
        )
        return result.points

    def count_chunks(self):
        return int(self.client.count(collection_name=self.collection_name, exact=True).count)

    def get_all_chunks(self):
        records, _ = self.client.scroll(collection_name=self.collection_name, limit=10000,
                                        with_payload=True, with_vectors=False)
        return [Chunk(content=(r.payload or {}).get("content", ""),
                      metadata=(r.payload or {}).get("metadata", {})) for r in records]

    def delete_by_document_id(self, document_id):
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(must=[FieldCondition(
                key="metadata.document_id", match=MatchValue(value=document_id)
            )]), wait=True,
        )

    def delete_by_metadata(self, key, value):
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(must=[FieldCondition(
                key=f"metadata.{key}", match=MatchValue(value=value)
            )]), wait=True,
        )

    def close(self):
        if self.client is not None:
            self.client.close()
            self.client = None
