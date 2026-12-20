---
title: ForensicQuery
emoji: 🔎
colorFrom: blue
colorTo: purple
sdk: gradio
sdk_version: 5.9.1
app_file: app.py
---

# ForensicQuery

ForensicQuery is a fictional case-file RAG demo. It retrieves passages from the
local FAISS index and generates cited answers, or abstains when it cannot ground
an answer in the evidence.

## Run locally

1. Install the project dependencies:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Set `GEMINI_API_KEY` in your local `.env` file. Optionally set `GEMINI_MODEL`;
   it defaults to `gemini-2.5-flash`.

3. If you have not created the FAISS index yet, build it:

   ```powershell
   .\.venv\Scripts\python.exe ingest.py
   ```

4. Start the API and static frontend:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn server:app --reload
   ```

5. Open <http://localhost:8000>.

The API also exposes `/api/info`, `/api/examples`, and `/api/ask`. All case
documents are fictional and for demonstration only.

## Upload custom documents

Use the sidebar to select or drag in up to 10 `.txt` or `.csv` files, each no
larger than 1 MB. Uploaded files are indexed as a separate active collection;
the demo case remains available with **Reset to demo case**. Upload only
synthetic or non-sensitive files. Do not upload real evidence or personal data.
Upload batches are stored under the ignored `uploads/` directory.
