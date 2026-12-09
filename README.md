# Between the Lines

A Class 10 maths tutor that asks students to explain the jump between two lines of handwritten work. When the student stays stuck, it uses a small counterexample and then asks them to repair their original line.

## How it works

### Dynamic model selection and fallback

**The tutor chooses a model based on the reasoning in each reply.** Gemini 3.8 Flash reads the original notebook photo and identifies the first incorrect step. Gemini 3.5 Flash-Lite handles routine replies and privately rates the evidence in the student's response.

| Evidence | What the tutor does |
| --- | --- |
| **2 · Valid reasoning** | Explains why the move works and lets the student continue. |
| **1 · Partial understanding** | Asks a focused question. If the same gap persists, it hands off to Gemini 3.8 Flash. |
| **0 · Stuck or using an incorrect rule** | Hands off to Gemini 3.8 Flash for a focused hint or a small counterexample. |

**Uncertain judgments also go to Gemini 3.8 Flash** so it can check an unusual but potentially valid step. If the handwriting is unclear, the tutor asks the student to confirm it. **If Flash times out or returns HTTP 408, 503, or 504, the same request falls back to Flash-Lite.** Students see one tutor throughout.

### Asynchronous requests with a retry queue

**A background worker runs Gemini requests through an in-memory double-ended queue (`deque`).** Streamlit shows progress and prevents duplicate submissions in the same session. Jobs start in arrival order. **A timeout or temporary service failure sends the job to the back for one retry**, so jobs already waiting can go first.

Each Gemini call has a **20-second transport timeout**. A job expires if it waits more than **two minutes** before starting or retrying. Restarting the app clears pending jobs. Saved chats remain in SQLite.

### Saved chats and image handling

**SQLite stores previous chats locally**, including transcribed steps, messages, and tutoring state. The sidebar lets students reopen or delete attempts. A student reply and its feedback are saved together, so a failed request leaves no half-written exchange.

**The app saves transcripts and chat history. It does not write uploaded photo files to SQLite or disk.** Photos are handled in memory and sent to the Gemini Developer API for transcription. Students can also attach a new photo mid-chat to check updated work. Git ignores the local `chats.sqlite3` file.

### Scaling beyond a local prototype

`tutor.py` handles model calls, `request_queue.py` handles background jobs, and `storage.py` handles saved chats. A shared deployment could add accounts, per-user rate limits, Postgres for chat history, and a shared job queue for multiple workers.

## Run locally

1. Install Python 3.11 or later.
2. Create an API key for a free-tier project in [Google AI Studio](https://aistudio.google.com/app/apikey).
3. Copy `.env.example` to a file named `.env` in this folder. Open `.env` in your editor and paste the API key immediately after `GEMINI_API_KEY=`. The key is the value created in AI Studio. The Gmail password is only used to sign in to Google. Git ignores the local `.env` file.
4. In PowerShell, from this project folder, run the following.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m streamlit run app.py
   ```

   On macOS or Linux, use `python3 -m venv .venv`, install with `.venv/bin/python -m pip install -r requirements.txt`, then run `.venv/bin/python -m streamlit run app.py`. The same `.env` setup applies.

Upload one or two JPG or PNG photos in page order. An internet connection and available Gemini quota are required. The photos and relevant replies are processed by the Gemini Developer API. Use sample work without identifying details for the demo.

## Demo

**[Download the captioned demo (MP4, 4:21)](https://github.com/VarunBhatP/seekho-between-lines/releases/download/demo-video/Between.the.Lines.-.Captioned.Demo.mp4).** The recording includes the webcam introduction, the captioned screen walkthrough at 2× speed, and the webcam wrap-up.

Upload the [handwritten sample](sample_images/WhatsApp%20Image%202026-12-03%20at%208.01.38%20PM.jpeg) from `sample_images`. Use it in separate sessions so viewers can see how the replies change the lesson. The sample expands `(x - 4)²` as `x² + 16` when solving `(x - 4)² = 9`.

1. **Quick understanding.** Explain that squaring means multiplying `(x - 4)(x - 4)` and that the two cross terms are missing. Rewrite the line, continue solving, and submit both solutions for a check.
2. **Persistent confusion.** Say that squaring both terms is enough. When the tutor offers a numerical example, say which calculation is confusing. Work through the smaller calculation and return to the original line to repair it.

## Libraries

[Streamlit](https://streamlit.io/), [Google Gen AI SDK](https://github.com/googleapis/python-genai), [HTTPX](https://www.python-httpx.org/), [Pydantic](https://docs.pydantic.dev/), and [python-dotenv](https://github.com/theskumar/python-dotenv).
