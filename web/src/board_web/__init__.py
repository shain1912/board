import os


def main() -> None:
    import uvicorn

    uvicorn.run(
        "board_web.app:app",
        host=os.environ.get("BOARD_HOST", "127.0.0.1"),
        port=int(os.environ.get("BOARD_PORT", "8000")),
        reload=os.environ.get("BOARD_RELOAD") == "1",
    )
