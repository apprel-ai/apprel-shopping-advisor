from fastapi import HTTPException, APIRouter, Depends
import uuid
import time

from core.deps import validate_user
from src.api.controller import generate_chat_response, generate_show_more_response, generate_complete_response
from src.api.schemas.requests import ChatRequest, ShowSimilarRequest, CompleteRequest
from src.api.schemas.responses import ChatResponse, ShowSimilarResponse, CompleteResponse

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(
        request: ChatRequest,
        user: dict = Depends(validate_user)
) -> ChatResponse:
    """Request model for chat endpoint"""
    try:
        request_start_time = time.time()
        request_id = str(uuid.uuid4())

        user_id = user["user_id"]
        print(f"[DEBUG] REQUEST-{request_id}: New chat message received from user {user_id}")

        results, queries, reasoning, status = await generate_chat_response(
            user_id=user_id,
            chat=request.chat,
            country_code=request.country_code,
            gender=request.gender,
            min_price=request.min_price,
            max_price=request.max_price,
            currency=request.currency
        )

        print(f"[INFO] REQUEST-{request_id}: Chat response generated in {time.time() - request_start_time:.2f}s")

        return ChatResponse(
            results=results,
            queries=queries,
            reasoning=reasoning,
            status=status
        )

    except Exception as e:
        print(f"[ERROR] REQUEST-{request_id}: Error generating chat response: {e}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")


@router.post("/more", response_model=ShowSimilarResponse)
async def more(
        request: ShowSimilarRequest,
        user: dict = Depends(validate_user)
) -> ShowSimilarResponse:
    """Request model for show-similar products endpoint"""
    try:
        request_start_time = time.time()
        request_id = str(uuid.uuid4())

        user_id = user["user_id"]
        print(f"[DEBUG] REQUEST-{request_id}: New show-similar request received from user {user_id}")

        results, status = await generate_show_more_response(
            user_id=user_id,
            query=request.query
        )

        print(
            f"[INFO] REQUEST-{request_id}: Show-similar response generated in {time.time() - request_start_time:.2f}s")

        return ShowSimilarResponse(
            results=results,
            status=status
        )

    except Exception as e:
        print(f"[ERROR] REQUEST-{request_id}: Error generating show-similar response: {e}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")


@router.post("/complete", response_model=CompleteResponse)
async def complete(
        request: CompleteRequest,
        user: dict = Depends(validate_user)
) -> CompleteResponse:
    """Request model for completing an outfit with suggested products endpoint"""
    try:
        request_start_time = time.time()
        request_id = str(uuid.uuid4())

        user_id = user["user_id"]
        print(f"[DEBUG] REQUEST-{request_id}: New complete the look request received from user {user_id}")

        results, status = await generate_complete_response(
            user_id=user_id,
            query=request.query,
            country_code=request.country_code,
            gender=request.gender,
            min_price=request.min_price,
            max_price=request.max_price,
            currency=request.currency
        )

        print(
            f"[INFO] REQUEST-{request_id}: Complete the look response generated in {time.time() - request_start_time:.2f}s")

        return CompleteResponse(
            results=results,
            status=status
        )

    except Exception as e:
        print(f"[ERROR] REQUEST-{request_id}: Error generating complete the look response: {e}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
