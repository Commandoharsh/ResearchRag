from backend.rag.retrieval.rrf import reciprocal_rank_fusion


class HybridRetriever:
    def __init__(self, semantic_retriever, bm25_retriever):
        self.semantic_retriever = semantic_retriever
        self.bm25_retriever = bm25_retriever

    def retrieve(self, query, top_k=5, user_id=None, workspace_id=None):
        kwargs = {"top_k": top_k, "user_id": user_id, "workspace_id": workspace_id}
        dense = self.semantic_retriever.retrieve(query, **kwargs)
        sparse = self.bm25_retriever.retrieve(query, **kwargs)
        return reciprocal_rank_fusion([dense, sparse], top_k=top_k)
