from typing import Optional
from pydantic import BaseModel, Field


class SmartPick(BaseModel):
    """Smart pick suggestion based on user's wardrobe"""
    query: Optional[str] = Field(..., description="Search query for smart pick suggestion")
    reasoning: Optional[str] = Field(..., description="Reasoning for the smart pick suggestion")
    match_score: Optional[float] = Field(2.5,
                                         description="Score from 0 to 5) indicating how well the suggestion matches the detected item")
    product_url: Optional[str] = Field(..., description="URL to the product for smart pick suggestion")
    image_url: Optional[str] = Field(..., description="URL to the product image for smart pick suggestion")
    brand: Optional[str] = Field(..., description="Brand of the product for smart pick suggestion")
    color: Optional[str] = Field(..., description="Color of the product for smart pick suggestion")
    price: Optional[float] = Field(..., description="Price of the product for smart pick suggestion")
    currency: Optional[str] = Field(..., description="Currency of the price for smart pick suggestion")
    program_name: Optional[str] = Field(..., description="Program name for smart pick suggestion")
    product_name: Optional[str] = Field(..., description="Name of the product for smart pick suggestion")
    details: Optional[str] = Field(..., description="Description of the product for smart pick suggestion")

    def to_dict(self) -> dict:
        """Convert the SmartPick to a dictionary for JSON serialization"""
        return {
            "query": self.query,
            "reasoning": self.reasoning,
            "match_score": self.match_score,
            "product_url": self.product_url,
            "image_url": self.image_url,
            "brand": self.brand,
            "color": self.color,
            "price": self.price,
            "currency": self.currency,
            "program_name": self.program_name,
            "product_name": self.product_name,
            "details": self.details
        }
