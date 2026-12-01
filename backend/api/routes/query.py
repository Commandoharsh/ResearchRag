from fastapi import APIRouter, Depends, HTTPException

from backend.api.dependencies import get_current_user
from backend.api.schemas import QueryRequest
from backend.rag.application import create_rag_application

router = APIRouter(prefix="/query", tags=["Query"])


@router.post("")
async def query_rag(
    request: QueryRequest,
    current_user=Depends(get_current_user),
):
    try:
        result = create_rag_application().query(
            question=request.question,
            conversation_context=request.conversation_context,
            user_id=current_user.id,
        )
        citations = [
            {
                "source_id": item.source_id,
                "source": item.source,
                "filename": item.source,
                "page": item.page,
                "chunk_id": item.chunk_id,
                "excerpt": item.excerpt,
                "score": item.score,
            }
            for item in result.get("citations", [])
        ]
        return {
            "question": result["question"],
            "rewritten_query": result["rewritten_query"],
            "answer": result["answer"],
            "citations": citations,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="RAG query failed.") from exc
