import logging
import time
from typing import Annotated, Any

import httpx
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedPrincipal(BaseModel):
    cognito_sub: str
    username: str
    client_id: str
    scopes: list[str]


class CognitoJWTVerifier:
    def __init__(self, settings: Settings, cache_ttl_seconds: int = 3600) -> None:
        self._settings = settings
        self._cache_ttl = cache_ttl_seconds
        self._jwks: dict[str, Any] | None = None
        self._jwks_fetched_at: float = 0.0

    @property
    def issuer(self) -> str:
        return (
            f"https://cognito-idp.{self._settings.AWS_REGION}.amazonaws.com/"
            f"{self._settings.COGNITO_USER_POOL_ID}"
        )

    @property
    def jwks_url(self) -> str:
        return f"{self.issuer}/.well-known/jwks.json"

    async def _get_jwks(self, force_refresh: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        if (
            not force_refresh
            and self._jwks is not None
            and (now - self._jwks_fetched_at) < self._cache_ttl
        ):
            return self._jwks

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(self.jwks_url)
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
                self._jwks = payload
                self._jwks_fetched_at = now
                return payload
        except (httpx.HTTPError, ValueError) as exc:
            logger.error("No se pudo obtener JWKS de Cognito: %s", exc)
            if self._jwks is not None:
                return self._jwks
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de autenticación no disponible temporalmente.",
            ) from exc

    async def verify_access_token(self, token: str) -> AuthenticatedPrincipal:
        try:
            unverified_header = jwt.get_unverified_header(token)
            kid = unverified_header.get("kid")
            if not kid:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Encabezado de token inválido.",
                )

            jwks = await self._get_jwks()
            key = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
            if key is None:
                jwks = await self._get_jwks(force_refresh=True)
                key = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)

            if key is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Firma del token no reconocida.",
                )

            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self.issuer,
                options={"verify_aud": False},
            )

            if claims.get("token_use") != "access":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="El token proporcionado no es un access token válido.",
                )

            client_id = str(claims.get("client_id", ""))
            if client_id not in self._settings.COGNITO_ALLOWED_CLIENT_IDS:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Cliente de aplicación no autorizado.",
                )

            sub = claims.get("sub")
            if not sub:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Claim 'sub' ausente en el token.",
                )

            raw_scope = str(claims.get("scope", ""))
            scopes = [s for s in raw_scope.split() if s]

            return AuthenticatedPrincipal(
                cognito_sub=str(sub),
                username=str(claims.get("username", "")),
                client_id=client_id,
                scopes=scopes,
            )
        except HTTPException:
            raise
        except JWTError as exc:
            logger.warning("Validación de JWT Cognito rechazada: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido o expirado.",
            ) from exc


def get_jwt_verifier(request: Request) -> CognitoJWTVerifier:
    verifier = getattr(request.app.state, "cognito_verifier", None)
    if isinstance(verifier, CognitoJWTVerifier):
        return verifier
    created = CognitoJWTVerifier(get_settings())
    request.app.state.cognito_verifier = created
    return created


async def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    verifier: Annotated[CognitoJWTVerifier, Depends(get_jwt_verifier)],
) -> AuthenticatedPrincipal:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales Bearer requeridas.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await verifier.verify_access_token(credentials.credentials)