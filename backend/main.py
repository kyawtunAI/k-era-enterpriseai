"""FastAPI entry point for K-Era EnterpriseAI."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.db import init_db
from backend.api import (upload, chat, status, auth, logs, jobs, apply, announcements,
                         leave, messages, events, marketing)

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the app starts: make sure the database tables exist.
    init_db()
    yield


app = FastAPI(title="K-Era EnterpriseAI", lifespan=lifespan)

# Allow the browser UI to call the API (handy if you later host the frontend separately).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(chat.router)
app.include_router(status.router)
app.include_router(logs.router)
app.include_router(jobs.router)
app.include_router(apply.router)
app.include_router(announcements.router)
app.include_router(leave.router)
app.include_router(messages.router)
app.include_router(events.router)
app.include_router(marketing.router)


@app.get("/")
def home():
    """Serve the web UI (upload + chat page)."""
    return FileResponse(FRONTEND, headers={"Cache-Control": "no-store"})


@app.get("/health")
def health():
    return {"status": "ok"}
