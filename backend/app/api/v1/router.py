from fastapi import APIRouter

from app.core.config import get_settings

api_router = APIRouter(prefix=get_settings().api_v1_prefix)
