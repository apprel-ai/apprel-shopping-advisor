from pydantic import BaseModel, Field
from typing import List, Optional


class ImageContent(BaseModel):
    """Source model for message content"""
    data: str = Field(..., description="Base64 encoded image data")
    media_type: str = Field(..., description="Media type of the image (e.g., 'image/png')")


class ImageMessage(BaseModel):
    """Message model for Anthropic chat API"""
    role: str = Field(..., description="Role of the message sender (options: 'user', 'assistant', 'system')")
    content: List[ImageContent] = Field(..., description="Content of the images")

    def to_dict(self):
        """Convert the ImageMessage to a dictionary format suitable for Anthropic API."""
        return {
            "role": self.role,
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": item.media_type,
                        "data": item.data
                    }
                } for item in self.content
            ]
        }


class TextMessage(BaseModel):
    """Message model for Anthropic chat API"""
    role: str = Field(..., description="Role of the message sender (options: 'user', 'assistant', 'system')")
    content: str = Field(..., description="Content of the text message")
    caching: Optional[bool] = Field(False, description="Optional flag to enable/disable caching for this message")

    def to_dict(self):
        """Convert the TextMessage to a dictionary format suitable for Anthropic API."""
        return {
            "role": self.role,
            "content": self.content
        }
