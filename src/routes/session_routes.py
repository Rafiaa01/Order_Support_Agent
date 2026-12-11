from fastapi import APIRouter, Depends, HTTPException, Request, status

from src.auth.authentication import get_current_customer
from src.services.session_services import SessionService

router = APIRouter(prefix="/sessions", tags=["Sessions"])


def get_session_service(request: Request) -> SessionService:
    return SessionService(request.app.state.session_store)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_session(
    request: Request,
    customer: dict = Depends(get_current_customer),  # noqa: B008
):
    service = get_session_service(request)
    return service.create_session(customer["customer_id"])


@router.get("")
def list_sessions(
    request: Request,
    customer: dict = Depends(get_current_customer),  # noqa: B008
):
    service = get_session_service(request)
    return service.list_sessions(customer["customer_id"])


@router.get("/{session_id}")
def get_session(
    session_id: str,
    request: Request,
    customer: dict = Depends(get_current_customer),  # noqa: B008
):
    service = get_session_service(request)

    session = service.get_session(
        session_id,
        customer["customer_id"],
    )

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    return session


@router.delete("/{session_id}")
def delete_session(
    session_id: str,
    request: Request,
    customer: dict = Depends(get_current_customer),  # noqa: B008
):
    service = get_session_service(request)

    deleted = service.delete_session(
        session_id,
        customer["customer_id"],
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    return {"message": "Session deleted successfully"}
