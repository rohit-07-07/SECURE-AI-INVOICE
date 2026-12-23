import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "core.asgi:application",
        host="127.0.0.1",
        port=8000,
        ws="websockets-sansio",
        lifespan="off",
        server_header=False,
        access_log=False,
        proxy_headers=False,
        ws_max_size=1024,
    )
