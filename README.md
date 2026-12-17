# K‑Era EnterpriseAI

### 🔗 Live app → **[enterpriseai.k-era.dev](https://enterpriseai.k-era.dev)**  ·  🔑 Sign in with Google

A **multi‑tenant enterprise AI workspace** — one private, secure place where a company can chat with its own documents, plan marketing campaigns, screen job applicants with AI, and run its day‑to‑day team operations (leave, messaging, events, announcements).

Built on a **100% free AI stack**: Groq LLM, local embeddings, Chroma vector search, and Neon Postgres.

<p>
  <a href="https://enterpriseai.k-era.dev"><img alt="Live" src="https://img.shields.io/badge/Live-enterpriseai.k--era.dev-10B981"></a>
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-Python%203.11-009688">
  <img alt="LangGraph" src="https://img.shields.io/badge/LangGraph-multi--agent-5A4FCF">
  <img alt="Chroma" src="https://img.shields.io/badge/Vector%20DB-Chroma-FF6B6B">
  <img alt="Postgres" src="https://img.shields.io/badge/DB-Neon%20Postgres-336791">
  <img alt="Auth" src="https://img.shields.io/badge/Auth-Google%20Sign--In-4285F4">
  <img alt="Docker" src="https://img.shields.io/badge/Deploy-Docker%20%2B%20Railway-0B0D0E">
</p>

> **Try it:** open the [live app](https://enterpriseai.k-era.dev), register your company with your Google account, and invite teammates by email — each invite is locked to the exact Google account it was sent to.

---

## ✨ Features

| Module | What it does |
|---|---|
| 🤖 **Document AI Chat** | ChatGPT‑style assistant that answers from the company's own documents (RAG). Streaming replies, follow‑up questions, and **a source citation on every answer**. |
| 📣 **Marketing AI** | A campaign planner that turns a short brief into a full strategy, plus a marketing research chat that **remembers the conversation**. |
| 🧑‍💼 **AI Recruitment & ATS** | Post a role, share a public apply page, and let AI **score & rank** each applicant into an Applied → Screen → Interview → Offer pipeline. |
| 📥 **Inbox** | Leave requests (submit → approve/deny), **real‑time 1:1 messaging** with live notifications, and company events with Yes/Maybe/No voting. |
| 📰 **Company News** | A social‑style announcement feed with photos, trending tags, and pinned updates. |
| 🔐 **Roles & Access** | **Google Sign‑In only** — no passwords. Admin / HR / Marketing / Staff roles, enforced **server‑side**. Invites are **locked to the invited Google account**, and each company's data is fully isolated (multi‑tenant). |
| 🛡️ **Safety** | A guardrail blocks unsafe input and a verifier checks every answer, so the assistant stays grounded in real documents. |

---

## 🏗️ Architecture

```mermaid
flowchart LR
    U[Browser UI] -->|REST / SSE| API[FastAPI backend]

    subgraph Backend
        API --> AG[LangGraph multi-agent]
        AG --> G1[Guardrail]
        G1 --> ORC[Orchestrator]
        ORC --> SP[Specialist / General agent]
        SP --> VER[Verifier]
        API --> RAG[Retrieval]
    end

    RAG -->|vector search| CH[(Chroma + local embeddings)]
    SP -->|LLM calls| GROQ[(Groq API)]
    API -->|SQL| PG[(Neon Postgres)]
```

**Request flow for a chat answer:** guardrail → orchestrator → specialist/general agent → verifier → streamed response, with sources retrieved from Chroma and all records stored in Postgres.

---

## 🧰 Tech stack

- **Backend:** FastAPI (Python), served with Uvicorn
- **Database:** PostgreSQL (Neon) via SQLAlchemy
- **Vector search:** Chroma (persistent, local) + `all-MiniLM-L6-v2` embeddings (local, free — no API)
- **LLM:** Groq (`openai/gpt-oss-20b`) via the OpenAI‑compatible SDK
- **Agents:** LangGraph multi‑agent orchestration
- **Auth:** Google Sign‑In (Google Identity Services, verified server‑side with `google-auth`) + JWT session tokens — passwordless
- **Email:** transactional invites via **Resend** (HTTPS API), sent from a branded domain address
- **Frontend:** single‑page vanilla JS + CSS (no framework), served by the backend
- **Deploy:** Docker on **Railway** with a persistent volume, behind a **custom domain on Cloudflare**

---

## 🚀 Run it locally

**1. Create a virtual environment and install dependencies**
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (use: source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
```

**2. Configure your environment**
```bash
copy .env.example .env          # Windows  (use: cp on macOS/Linux)
```
Then open `.env` and fill in your keys (see the table below).

**3. Start the server**
```bash
uvicorn backend.main:app --reload
```

Open **http://localhost:8000** for the app, or **http://localhost:8000/health** to check it's running.

### Environment variables

| Variable | Required | Description |
|---|:--:|---|
| `GROQ_API_KEY` | ✅ | Free key from [console.groq.com](https://console.groq.com) |
| `DATABASE_URL` | ✅ | Postgres connection string (e.g. a free [Neon](https://neon.tech) database) |
| `JWT_SECRET` | ✅ | Long random string for signing login tokens |
| `GOOGLE_CLIENT_ID` | ✅ | OAuth client ID from [Google Cloud Console](https://console.cloud.google.com) — enables Google Sign‑In |
| `LLM_MODEL` | – | Defaults to `openai/gpt-oss-20b` |
| `GROQ_BASE_URL` | – | Defaults to `https://api.groq.com/openai/v1` |
| `CHROMA_PATH` / `RAW_FILES_PATH` | – | Where the vector index and uploads are stored |
| `APP_BASE_URL` | – | Public URL (used for invite links) |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_FROM` | – | Enable invite emails. For [Resend](https://resend.com): `SMTP_HOST=smtp.resend.com`, `SMTP_USER=resend`, `SMTP_PASSWORD=<your re_ API key>`. When the host is Resend, the app sends via Resend's **HTTPS API** (so it works on hosts that block SMTP ports). |
| `EMAIL_ENABLED` | – | `false` locally (see `.env.example`) so dev and test runs never send. Leave unset on Railway (`RAILWAY_ENVIRONMENT_NAME` marks the deploy) so production still emails real recipients. `true` forces sending. Reserved test domains (`example.com`, `.test`, `.invalid`, `.example`, `.localhost`) are always skipped. |

### Tests

```bash
pip install -r requirements-dev.txt
pytest
```

---

## ☁️ Deployment

The app ships with a `Dockerfile` and `railway.json` and deploys to **Railway** out of the box:

1. Push the repo to GitHub and create a Railway project from it.
2. Add a **persistent volume** mounted at `/app/data` (keeps uploads + the Chroma index across redeploys).
3. Set the environment variables above in Railway.
4. Generate a public domain — Railway injects `$PORT`, which the Dockerfile uses automatically.
5. *(Optional)* Point a **custom domain** at it via Cloudflare and verify a sending domain in **Resend** for branded invite emails.

The live deployment runs at **[enterpriseai.k-era.dev](https://enterpriseai.k-era.dev)** (custom domain on Cloudflare) and emails invites from a verified Resend domain. Postgres (Neon) and the LLM (Groq) are external managed services, so the container stays stateless apart from the mounted volume.

---

## 📁 Project structure

```
backend/
  api/          # route handlers (chat, auth, jobs, marketing, inbox, news, …)
  agents/       # LangGraph agents + the AI résumé scanner
  ingestion/    # document extract → clean → chunk → embed → store
  retrieval/    # vector search + reranking
  guardrails/   # safety checks
  auth/         # JWT + RBAC dependencies
  models.py     # SQLAlchemy tables
  main.py       # FastAPI entry point
frontend/
  index.html    # the full single-page app
  apply.html    # public job application page
Dockerfile · railway.json · requirements.txt
```

---

> Built as a portfolio / "AI as a Service" project to demonstrate an end‑to‑end, production‑style AI application: RAG, multi‑agent orchestration, multi‑tenancy, role‑based access, and cloud deployment.
