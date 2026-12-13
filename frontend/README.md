# Frontend — simple web UI

A single self-contained page: `index.html`. It has an **upload** section and a **chat**
section, and talks to the backend API (`/upload`, `/status`, `/uploads`, `/chat`).

There is nothing to build or install. FastAPI serves this page at the home address, so you
just run the backend and open it:

```bash
uvicorn backend.main:app --reload
# then open http://localhost:8000/
```

> Want a fancier frontend later? You can rebuild this in Next.js (`npx create-next-app`)
> and point it at the same API. The simple page here keeps the project easy to run and
> deploy as one service.
