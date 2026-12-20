# Required backend integration change: CORS

Your uploaded `app/main.py` currently does not configure CORS. A browser frontend served from Vite (`http://localhost:5173`) cannot call FastAPI (`http://127.0.0.1:8000`) without it.

Add:

```python
from fastapi.middleware.cors import CORSMiddleware
```

Then immediately after `app = FastAPI(...)`, add:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

Restart the backend. Keep production origins explicit rather than using `*`.
