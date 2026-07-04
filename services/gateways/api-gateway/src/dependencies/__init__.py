"""Gateway dependencies."""

from typing import Annotated
from fastapi import Depends, Request
from src.config import GatewayConfig, get_gateway_config


async def get_gateway_config_dependency() -> GatewayConfig:
    """Get gateway configuration."""
    return get_gateway_config()


GatewayConfigDep = Annotated[GatewayConfig, Depends(get_gateway_config_dependency)]


__all__ = ["get_gateway_config_dependency", "GatewayConfigDep"]
