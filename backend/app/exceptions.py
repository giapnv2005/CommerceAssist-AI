from fastapi import HTTPException, status


def bad_request(detail: str = "Bad request") -> None:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)