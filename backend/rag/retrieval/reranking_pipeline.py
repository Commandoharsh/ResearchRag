class RerankingPipeline:
    def __init__(self, retriever, reranker):
        self.retriever = retriever
        self.reranker = reranker

    def retrieve(self, query, retrieval_k=20, final_k=5, top_k=None, user_id=None, workspace_id=None):
        if top_k is not None:
            final_k = top_k
        kwargs = {}
        if user_id is not None:
            kwargs["user_id"] = user_id
        if workspace_id is not None:
            kwargs["workspace_id"] = workspace_id
        candidates = self.retriever.retrieve(query, top_k=retrieval_k, **kwargs)
        return self.reranker.rerank(query, candidates, top_k=final_k)
