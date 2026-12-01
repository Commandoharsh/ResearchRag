class RerankingPipeline:
    def __init__(self, retriever, reranker):
        self.retriever = retriever
        self.reranker = reranker

    def retrieve(
        self,
        query: str,
        retrieval_k: int = 20,
        final_k: int = 5,
        top_k: int | None = None,
        user_id: str | None = None,
    ):
        if top_k is not None:
            final_k = top_k
        if user_id is None:
            candidates = self.retriever.retrieve(query, top_k=retrieval_k)
        else:
            candidates = self.retriever.retrieve(
                query, top_k=retrieval_k, user_id=user_id
            )
        return self.reranker.rerank(query, candidates, top_k=final_k)
