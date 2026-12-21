
from fastapi import Request
from ..services.image_service import ImageService

def get_image_service(request: Request)-> ImageService:
    return request.app.state.image_service