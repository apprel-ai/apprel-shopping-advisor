from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from firebase_admin import auth
from src.core.config import settings

# auto_error=False allows us to handle the error manually for better 401/403 responses
security = HTTPBearer(auto_error=False)


async def validate_user(res: HTTPAuthorizationCredentials = Depends(security)):
    try:
        # In debug mode, bypass token verification
        # This is useful for local development and testing without needing to generate Firebase tokens.

        if settings.DEBUG:
            return {
                "user_id": "debug"
            }

        if not res:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing authentication token"
            )

        # Verify the Firebase ID token
        decoded_token = auth.verify_id_token(res.credentials, check_revoked=True)

        return decoded_token  # Contains 'uid', 'email', etc.
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
