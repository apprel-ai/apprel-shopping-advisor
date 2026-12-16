from pydantic import BaseModel, Field
from typing import List

from src.api.schemas.common import SmartPick


class ChatResponse(BaseModel):
    """Response model for chat endpoint"""
    results: List[SmartPick] = Field(..., description="Results for each chat message")
    queries: List[str] = Field(..., description="Query strings for the chat message")
    reasoning: str = Field(..., description="Reasoning for the chat message")
    status: str = Field("ok", description="Status of the chat operation")


class ShowSimilarResponse(BaseModel):
    """Response model for show-similar products endpoint"""
    results: List[SmartPick] = Field(..., description="Results for show similar products request")
    status: str = Field("ok", description="Status of the show similar products operation")


class CompleteResponse(BaseModel):
    """Response model for complete the look endpoint"""
    results: List[SmartPick] = Field(..., description="Results for the complete request")
    status: str = Field("ok", description="Status of the complete operation")


class CompleteRawResponse(BaseModel):
    """Response model for complete the look endpoint with raw data"""
    results: List[SmartPick] = Field(..., description="Results for the complete request with raw data")
    status: str = Field("ok", description="Status of the complete operation with raw data")


class RefineResponse(BaseModel):
    """Response model for refine the item in the outfit endpoint"""
    results: List[SmartPick] = Field(..., description="Results for the refine request")
    status: str = Field("ok", description="Status of the refine operation")
