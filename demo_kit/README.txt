NovaTech Solutions — Demo Kit
=============================

This folder has everything you need to demo both parts of the app.

WHAT'S INSIDE
-------------
company_documents/        3 policy files to upload (HR, IT Security, Expense)
questions_and_answers.txt  2 questions (easy + hard) with correct answers, and 1
                           unanswerable question the AI should refuse
job_description_AI_Engineer.txt   paste this when creating a job in the Resume Scanner
candidates/               2 CVs to apply with (an AI engineer, and a marketing manager)


PART 1 — KNOWLEDGE ASSISTANT DEMO
---------------------------------
1. Log in / register a company (e.g. "NovaTech").
2. Upload the 3 files in company_documents/ (set them as Public).
3. Ask the 3 questions in questions_and_answers.txt and compare with the correct answers:
   - Q1 (easy)  -> should answer "20 days" with a source.
   - Q2 (hard)  -> should say "No" (probation limits remote to 2 days/week).
   - Q3 (pets)  -> should say it doesn't know (NOT invent an answer).


PART 2 — RESUME SCANNER DEMO
----------------------------
1. In the admin Recruiting panel, create a job titled "AI Engineer" and paste the text
   from job_description_AI_Engineer.txt as the description.
2. Copy the public apply link.
3. Open the link and apply twice, uploading each CV from candidates/:
   - Priya Sharma (AI engineer)      -> expect a HIGH score, with a few missing skills
                                        (e.g. SQL, cloud, LangChain).
   - David Lee (marketing manager)   -> expect a LOW score, most required skills missing.
4. Back in the dashboard, click "view" to see them ranked best-first, with the suggested
   action (Shortlist / Maybe / Reject).

FILE FORMATS (shows the app handles different types)
- Company documents: PDF files.
- Priya's CV: PDF.   David's CV: Word (.docx).
- Job description, questions, and this README: plain text (for copy-paste / reference).
