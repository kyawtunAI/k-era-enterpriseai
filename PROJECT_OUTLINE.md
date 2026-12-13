# Enterprise Knowledge Assistant — Project Outline (Final)

> A self-serve, multi-agent AI assistant. Any company uploads their documents, the
> system cleans and indexes them, and employees get trustworthy answers backed by
> real sources — with each company's data kept fully separate.

---

## 1. What this project is (in one paragraph)

Companies have lots of scattered documents (HR policies, IT guides, finance rules).
Employees waste time hunting for answers. This assistant fixes that: a company uploads
their files, an AI pipeline cleans and stores them, and then employees can just **ask
questions in plain English** and get correct answers **with citations**. It is built
as a **multi-agent system** with **RAG** (retrieval-augmented generation), it is
**multi-tenant** (many companies, fully isolated), and it has **guardrails,
observability, and evaluation** — the things real enterprise products need.

---

## 2. Why this is a strong portfolio project

It demonstrates, in one project, every skill a senior AI / agentic / LLM engineer is
expected to have:

- Multi-agent design (agents at both ingestion time and query time)
- RAG done properly (chunking, embeddings, vector search, re-ranking)
- Multi-tenancy and data isolation (a real enterprise concern)
- LLM safety: guardrails, anti-hallucination, fact preservation
- Background processing / job queues (real system design)
- Observability and evaluation (proving it works, not just running)

---

## 3. Key features (the full list)

### Setup features (used when onboarding a company)
- **Self-serve document upload** — upload PDFs, Word docs, text files.
- **Document cleaning agent** — turns messy files into clean, structured Markdown
  (rebuilds tables, describes images/charts with a vision model, removes noise).
- **"Skip if clean" router** — already-neat files bypass the cleaning agent to save
  cost and time.
- **Background processing** — files are processed asynchronously; the UI shows live
  status ("3 of 10 files ready").
- **Per-company knowledge base** — every chunk is tagged with a tenant ID.

### Answering features (used every day)
- **Guardrails + access check** — blocks unsafe/injection requests and enforces who
  can ask what.
- **General agent (default)** — a single agent that can answer any question from the
  uploaded docs. This alone works for a small startup with no departments.
- **Adaptive specialists (optional)** — for bigger companies, focused expert agents
  appear *based on the company's own documents* (auto-detected topics or configured),
  not a fixed HR/IT/Finance list. A startup might get "Product / Onboarding / Legal";
  an enterprise might get "HR / Security / Sales."
- **Orchestrator agent** — routes each question to the General agent or the right
  specialist (only active when specialists exist).
- **RAG retrieval** — searches only *this company's* documents, then re-ranks results.
- **Verifier agent** — checks the answer is factual and every claim has a source.
- **Answers with citations** — every answer links to the exact source documents.

### Trust & operations features
- **Multi-tenancy / data isolation** — Company A can never see Company B's data.
- **Role-based access control (RBAC)** — inside a company, roles limit what each
  person can retrieve (e.g. only HR sees salary docs).
- **Observability** — full tracing of every step (which agent ran, what it retrieved,
  latency, cost).
- **Evaluation** — an automated test set that scores answer quality.

### Recruiting feature — Resume Scanner (automation)
- **Jobs + public apply link** — an admin creates a job (title + description); the system
  makes a public link where candidates submit their CV (no login).
- **Scanning agents** — for each CV, an Extractor → Scorer → Summarizer pipeline (LangGraph)
  reads the CV, scores it against the job (0–100 + matched/missing skills), and writes a
  short verdict.
- **Ranked dashboard** — the admin sees candidates ranked best-first, with explainable
  scores. AI gives a suggestion; the human makes the final decision.
- **Responsible AI** — scores only on job-relevant things (skills/experience), never on
  name, gender, age, or nationality.
- Reuses file reading, cleaning, background jobs, auth, multi-tenancy, and observability.

---

## 4. Architecture — two pipelines

The system has two separate journeys. Think of them as two pipelines.

### Pipeline A — Ingestion (runs when a company uploads files)

```
Upload files
     |
     v
Save raw files (storage)
     |
     v
Extract text
     |
     v
Is the file messy?  --No--> (skip cleaning)
     | Yes                       |
     v                           |
Cleaning agent (vision LLM)      |
  - rebuild tables               |
  - describe images/charts       |
  - remove noise                 |
  - reformat, NEVER change facts |
     |                           |
     +-------------+-------------+
                   v
              Chunk text
                   v
              Embed chunks
                   v
   Store in vector DB (tagged with tenant ID)
                   v
              Status: READY
```

### Pipeline B — Query (runs when an employee asks a question)

```
Employee question
        |
        v
Guardrails + access check
        |
        v
Orchestrator agent
        |
   Does this company have specialists?
        |
   +----No----------------------+----Yes------------------+
   v                            |                          v
General agent                  |          route to the matching specialist
(answers anything)             |          (topics auto-detected from THIS
   |                           |           company's docs, e.g. Product /
   |                           |           Onboarding / Legal, or HR / Sales)
   +-------------+-------------+--------------------------+
                 v
        Retrieval (RAG)  --> searches ONLY this company's docs, then re-ranks
                 v
        The agent writes the answer (using retrieved sources only)
                 v
        Verifier agent  (facts correct? every claim has a source?)
                 v
        Answer with citations
```

**Adaptive by design:** a small startup with no departments just uses the **General
agent** — it still gets full RAG over its own docs. A bigger company gets **specialist
agents that match its actual documents**, not a hardcoded HR/IT/Finance list. Same
product, scales from a 3-person startup to a 5,000-person enterprise.

**Key point:** agents appear in *both* pipelines — a **cleaning agent** at ingestion
time, and **orchestrator / general / specialist / verifier** agents at query time. Most
projects only have query-time agents; having both makes yours stand out.

---

## 5. The agents (each does one job)

| Agent | When it runs | Its one job |
|---|---|---|
| **Cleaning agent** | Ingestion | Turn messy files into clean Markdown, without changing facts |
| **Orchestrator** | Query | Read the question, send it to the General agent or a specialist |
| **General agent** | Query | Answer any question from the company's docs (the default; enough on its own for a small startup) |
| **Adaptive specialists** | Query | Optional experts created from the company's own document topics (e.g. Product, Legal, HR) — only for bigger companies |
| **Verifier** | Query | Check the answer is factual and fully sourced |

Design rule: **each agent is small and does one thing well.** This is the core idea of
multi-agent design. Specialists are an *optimization for large companies*, not a
requirement — the General agent + RAG is a complete product by itself.

---

## 6. RAG design details

**Ingestion half (offline):**
1. Extract text from each file.
2. (If messy) run the cleaning agent.
3. Chunk the clean text into small, meaningful pieces.
4. Embed each chunk into a vector.
5. Store in the vector DB, **tagged with the tenant ID** (and access role).

**Retrieval half (live):**
1. Embed the user's question.
2. Search for the closest chunks — **filtered by tenant ID and the user's role**.
3. Re-rank the results so the best chunk is on top.
4. Give those chunks to the specialist agent to write the answer.

**Senior touches:** experiment with chunk size, add a re-ranker, and always filter by
tenant + role at retrieval time.

---

## 7. Security & multi-tenancy (the most important part)

- Every company gets a **tenant ID**.
- Every stored chunk carries its tenant ID (and an access role tag).
- **Every retrieval query filters by tenant ID** — no exceptions. This is what stops
  data leaking between companies.
- **RBAC:** roles inside a company limit what a person can retrieve.
- **Anti-hallucination:** the verifier rejects answers without valid sources; the
  cleaning agent is forbidden from changing facts, and the original file is kept for
  comparison.
- **Guardrails:** block prompt injection ("ignore your rules"), block data-leak
  attempts, refuse politely when there is no good source.

**Data isolation choice (with Chroma):** start with a *shared collection, filtered by a
`tenant_id` in each chunk's metadata* (simple, common — Chroma supports metadata
filters on every query). Mention *a separate Chroma collection per company* as a "how
I'd scale this / stronger isolation" talking point.

---

## 8. Tech stack

| Layer | Choice | Why |
|---|---|---|
| LLM | OpenAI (GPT models via the OpenAI SDK) | Strong tool use, long docs, vision (GPT-4o) for cleaning |
| Embeddings | OpenAI `text-embedding-3` | Turn text chunks into vectors |
| Agent orchestration | LangGraph *or* the OpenAI Agents SDK | Build multi-agent flows |
| Vector DB | Chroma | Store & search embeddings; per-company collections |
| Database | PostgreSQL (SQLAlchemy) | Companies, users, uploaded-file records + status, roles |
| Backend | FastAPI (Python) | API for upload + chat |
| Background jobs | Celery (or a task queue) | Process uploads without freezing the app |
| File storage | Local folder or S3 | Hold raw uploaded files |
| Frontend | Next.js / React | Upload page + chat page |
| Tracing / eval | Langfuse | See and debug every step; score quality |
| Deploy | Docker + one cloud | Package and ship |

---

## 9. Build plan (phase by phase)

Build in stages. Each phase is a working demo on its own. **Finish each phase before
starting the next.**

- **Phase 0 — Upload & ingest.**
  Upload files → cleaning agent → chunk → embed → store → basic Q&A over uploaded docs.
  *(A great, self-contained first milestone.)*

- **Phase 1 — Solid RAG.**
  The **General agent** answers **with citations**, plus re-ranking and chunk-size
  tuning. This already works for any company, including a small startup.

- **Phase 2 — Adaptive multi-agent answering.**
  Add the orchestrator + **specialists that adapt to each company's documents**
  (auto-detected topics or per-tenant config). The General agent stays as the default
  fallback, so small companies are unaffected.

- **Phase 3 — Trust layer.**
  Add the verifier agent + guardrails.

- **Phase 4 — Multi-tenancy + RBAC.**
  Tenant isolation at retrieval; roles limit what each person sees.

- **Phase 5 — Observability + evaluation.**
  Add Langfuse tracing and an automated evaluation set. *(The senior differentiator.)*

---

## 10. Suggested folder structure

```
enterprise-knowledge-assistant/
├── frontend/                 # Next.js: upload page + chat page
├── backend/
│   ├── api/                  # FastAPI routes (upload, chat, status)
│   ├── ingestion/
│   │   ├── extract.py        # get text out of files
│   │   ├── cleaning_agent.py # messy -> clean Markdown (no fact changes)
│   │   ├── chunk.py
│   │   └── embed_store.py    # embed + save to vector DB (with tenant ID)
│   ├── agents/
│   │   ├── orchestrator.py    # routes to general agent or a specialist
│   │   ├── general_agent.py   # default; answers anything from the docs
│   │   ├── specialists.py     # adaptive experts built from each company's topics
│   │   ├── topic_detect.py    # find document topics at ingestion time
│   │   └── verifier.py
│   ├── retrieval/            # search + re-rank (filtered by tenant + role)
│   ├── guardrails/
│   ├── tenancy/              # tenant IDs, RBAC
│   └── workers/              # background jobs (Celery)
├── eval/                     # test questions + scoring
├── docker/
└── PROJECT_OUTLINE.md        # this file
```

---

## 11. Evaluation & observability

- **Evaluation set:** ~50 questions with known-correct answers. Auto-score the system
  on: *Did it answer correctly? Did it cite a real source? Did it refuse when it
  should?* Track a score like "87% correct with valid sources."
- **Observability (Langfuse):** trace every request — which agent ran, what was
  retrieved, latency, and token cost. Being able to *debug any answer* is a huge signal.

---

## 12. How to present it (this gets interviews)

- **README** with the architecture diagram and a "why I designed it this way" section.
- **2–3 minute demo video:** show an upload → cleaning → question flow, *and* the
  Langfuse trace behind an answer.
- **Evaluation scores page:** your quality numbers.
- **One "hard problem" write-up:** e.g. *"How I stopped data leaking between companies"*
  or *"How I cleaned messy PDFs without the LLM changing the facts."*

---

## 13. Stretch goals (optional, if you want to go further)

- More document sources: connect to Google Drive / Slack / Confluence.
- Conversation memory (follow-up questions).
- Feedback buttons (thumbs up/down) that feed back into evaluation.
- Streaming answers (word-by-word) for a better feel.
- Admin dashboard: which docs are used most, unanswered questions.

---

## 14. Skills this project proves (for your resume)

- Agentic AI: multi-agent orchestration, ingestion + query-time agents
- LLM engineering: prompting, tool use, vision models, anti-hallucination
- RAG: chunking, embeddings, vector search, re-ranking
- Enterprise system design: multi-tenancy, RBAC, background jobs, isolation
- MLOps: observability, tracing, evaluation
- Full-stack delivery: API, frontend, containerized deployment
