from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/health", summary="Is the service working?")
async def get_health(request: Request) -> dict[str, str]:
    # When MongoDB does not answer, the handler in errors.py turns the error into a 503.
    await request.app.state.database.command("ping")
    return {"status": "ok"}
