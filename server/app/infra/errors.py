"""Error bodies in the contract shape: {"error": {"code", "message"}}; messages are human-safe."""

from fastapi.responses import JSONResponse


def error_response(code: str, message: str, status_code: int) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status_code)
