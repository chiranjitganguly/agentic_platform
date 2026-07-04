"""JWT token management for authentication."""

from datetime import datetime, timedelta
from typing import Any, Optional

import jwt

from platform_sdk.config import Settings
from platform_sdk.exceptions import AuthenticationError
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class JWTManager:
    """JWT token creation and validation."""

    def __init__(self, settings: Settings):
        """Initialize JWT manager.

        Args:
            settings: Platform settings
        """
        self.settings = settings

    def create_access_token(
        self,
        subject: str,
        data: Optional[dict[str, Any]] = None,
        expires_delta: Optional[timedelta] = None,
    ) -> str:
        """Create JWT access token.

        Args:
            subject: Token subject (user ID)
            data: Additional claims to include
            expires_delta: Token expiration time (optional)

        Returns:
            Encoded JWT token
        """
        to_encode = data.copy() if data else {}
        to_encode["sub"] = subject

        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(
                minutes=self.settings.access_token_expire_minutes
            )

        to_encode["exp"] = expire
        to_encode["iat"] = datetime.utcnow()
        to_encode["iss"] = self.settings.jwt_issuer
        to_encode["aud"] = self.settings.jwt_audience

        encoded_jwt = jwt.encode(
            to_encode,
            self.settings.secret_key,
            algorithm=self.settings.algorithm,
        )

        logger.info("JWT token created", subject=subject)

        return encoded_jwt

    def verify_token(self, token: str) -> dict[str, Any]:
        """Verify and decode JWT token.

        Args:
            token: Encoded JWT token

        Returns:
            Decoded token payload

        Raises:
            AuthenticationError: If token is invalid or expired
        """
        try:
            payload = jwt.decode(
                token,
                self.settings.secret_key,
                algorithms=[self.settings.algorithm],
                audience=self.settings.jwt_audience,
                issuer=self.settings.jwt_issuer,
            )

            logger.info("JWT token verified", subject=payload.get("sub"))

            return payload

        except jwt.ExpiredSignatureError:
            logger.warning("JWT token expired")
            raise AuthenticationError("Token has expired")

        except jwt.InvalidTokenError as e:
            logger.warning("Invalid JWT token", error=str(e))
            raise AuthenticationError("Invalid token")

    def get_subject_from_token(self, token: str) -> str:
        """Extract subject from JWT token.

        Args:
            token: Encoded JWT token

        Returns:
            Token subject (user ID)

        Raises:
            AuthenticationError: If token is invalid
        """
        payload = self.verify_token(token)
        subject = payload.get("sub")

        if not subject:
            raise AuthenticationError("Token missing subject")

        return subject
