from typing import List, Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Request model for chat endpoint"""
    chat: List[dict] = Field(..., description="List of chat messages for chat recommendations")
    country_code: Optional[str] = Field(None, description="Country code for region-specific chat recommendations")
    gender: Optional[str] = Field(None, description="User's gender for style recommendations")
    min_price: Optional[float] = Field(None, description="Minimum price for style recommendations")
    max_price: Optional[float] = Field(None, description="Maximum price for style recommendations")
    currency: Optional[str] = Field(
        None,
        description="Currency code for filtering and returned prices (e.g., 'USD'). If 'none' or invalid, country-based currency is used.",
    )


class ShowSimilarRequest(BaseModel):
    """Request model for show-similar products endpoint"""
    query: str = Field(..., description="Query string for finding similar products")


class CompleteRequest(BaseModel):
    """Request model for complete the look endpoint"""
    query: str = Field(..., description="Query string for finding complementary products")
    country_code: Optional[str] = Field(None, description="Country code for region-specific outfit recommendations")
    gender: Optional[str] = Field(None, description="User's gender for outfit recommendations")
    min_price: Optional[float] = Field(None, description="Minimum price for outfit recommendations")
    max_price: Optional[float] = Field(None, description="Maximum price for outfit recommendations")
    currency: Optional[str] = Field(
        None,
        description="Currency code for filtering and returned prices (e.g., 'USD'). If 'none' or invalid, country-based currency is used.",
    )


class CompleteRawRequest(BaseModel):
    """Request model for complete the look endpoint with raw data"""
    item_id: str = Field(..., description="ID of the item to complete the look")


class RefineRequest(BaseModel):
    """Request model for refine the item in the outfit endpoint"""
    refine_item_id: str = Field(..., description="ID of the item to refine in the outfit")
    outfit_item_ids: List[str] = Field(..., description="List of item IDs in the outfit for refinement")
