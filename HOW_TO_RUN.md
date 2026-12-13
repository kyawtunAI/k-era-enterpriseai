# How to Run the App

Simple steps to start the Enterprise Knowledge Assistant on your computer.

---

## What you need first

- **Python 3.10+** installed.
- **Internet on** — the app uses Groq (the AI) and Neon (the database) online.
- A **`.env` file** in this folder with your keys already filled in:
  - `GROQ_API_KEY` (free, from https://console.groq.com)
  - `DATABASE_URL` (free, from https://neon.tech)

> If `.env` is missing, copy `.env.example` to `.env` and fill in those two values.

---

## First time only: set up (skip if already done)

Open a terminal **in this project folder** and run these once:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

This creates the toolbox (`.venv`) and installs everything the app needs.

---

## Every time: run the app

From this project folder, run:

```bash
.venv/Scripts/python.exe -m uvicorn backend.main:app --reload
```

Wait until you see a line like **`Application startup complete.`**

Then open this address in your browser:

```
http://localhost:8000/
```

You'll see a **login page**. First time:
1. Click **Register company**, enter a company name + your email + a password → you become
   the **admin** of that company.
2. Then you can **upload documents** and **ask questions**. As admin you can also **invite**
   teammates by email (they join as employees) and mark documents **restricted** (only
   admins can see those).
3. Returning users just **Log in**. Invited users click their invite link and set a password.

**To stop the app:** press `Ctrl + C` in the terminal.

---

## Useful addresses (while the app is running)

| Address | What it is |
|---|---|
| `http://localhost:8000/` | The website (upload + chat) |
| `http://localhost:8000/docs` | A page to test each API directly |
| `http://localhost:8000/health` | Quick check it's alive (shows `{"status":"ok"}`) |

---

## Try it from the command line (optional)

To see the whole thing work without the website, run:

```bash
.venv/Scripts/python.exe try_it.py
```

This uploads the sample documents and asks a few questions, printing the answers.

---

## If something goes wrong

- **"model_not_found"** → your Groq key doesn't have that model. List your models and set a
  working one in `.env` as `LLM_MODEL`:
  ```bash
  .venv/Scripts/python.exe -c "from backend.llm.openai_client import client; [print(m.id) for m in client.models.list().data]"
  ```

- **Database connection error** → check `DATABASE_URL` in `.env`. It must start with
  `postgresql+psycopg://` and end with `?sslmode=require` (Neon needs SSL).

- **"Address already in use" / port 8000 busy** → something is already running on port 8000.
  Use a different port:
  ```bash
  .venv/Scripts/python.exe -m uvicorn backend.main:app --reload --port 8001
  ```
  then open `http://localhost:8001/`.

- **Blank page or "can't connect"** → make sure the terminal still shows the server running
  (you didn't press Ctrl + C), and that you typed the address with `http://`.

- **Answers are slow** → the first question each run can be slower (the AI model warms up).
  Later questions are faster.

---

## The short version

```bash
.venv/Scripts/python.exe -m uvicorn backend.main:app --reload
```
then open **http://localhost:8000/** — that's it.
