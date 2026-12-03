# Between the Lines

A Class 10 maths tutor that asks students to explain the jump between two lines of handwritten work. When the student stays stuck, it uses a small counterexample and then asks them to repair their original line.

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

## How it works

- `app.py` handles the upload, the two lines on screen, and conversation state.
- `tutor.py` uses Gemini 3.8 Flash to transcribe the work and check transitions in order. The response identifies the focus line and an opening question. If essential writing is unclear, the app asks for a confirmed transcription.
- Gemini 3.5 Flash-Lite drafts feedback and assesses the evidence in each reply. The internal rubric uses 2 for a valid move, 1 for partial understanding, and 0 for a misconception or a student who is stuck. It also flags uncertain judgments and whether the reply revisits the same obstacle.
- Gemini 3.8 Flash reviews the reply if the first assessment is uncertain, the student is stuck, or a focused question leaves the same gap unresolved. It can explain an unusual valid move, give a counterexample, or break an earlier example into a smaller calculation. The student sees one tutor and one response per reply.
- Both models use the same API key. Ordinary typed replies use one request, and escalated replies use two. You can attach updated handwritten work during a session. Flash-Lite transcribes the new photo in one additional request, then the tutor checks that text alongside any explanation you typed.
- If Gemini 3.8 Flash is temporarily unavailable (HTTP 503), the tutor retries that request once with Flash-Lite.

The model's diagnoses can be wrong. Test it with handwritten algebra, including valid skipped steps and ambiguous notation.

## Saved chats and scaling

The sidebar reopens or deletes saved attempts. SQLite stores the transcription, messages, and tutoring state in the ignored local `chats.sqlite3` file. The app saves each reply and its feedback together. Photo files are processed for transcription and stay out of the database.

Gemini work runs on a background thread. Streamlit polls while displaying progress and prevents duplicate submissions from the same session. The in-memory deque handles requests in arrival order and places a timed-out or temporarily unavailable job at the back for one retry. Individual Gemini calls have a 20-second transport timeout. A job that waits more than two minutes before starting or retrying expires. Pending jobs are cleared by an app restart. Completed chats remain in SQLite.

The database is shared by sessions running on the same local app. For a shared deployment, add accounts and per-user access checks, move the two tables to Postgres, and apply per-user Gemini rate limits. As conversations grow, pass a summary and the most recent turns to the model. `storage.py` contains the database operations, and `tutor.py` contains the Gemini calls.

## Demo

Record both sessions in a video up to five minutes and replace this note with its link.

Upload the [handwritten sample](sample_images/WhatsApp%20Image%202026-12-03%20at%208.01.38%20PM.jpeg) from `sample_images`. Use it in separate sessions so viewers can see how the replies change the lesson. The sample expands `(x - 4)²` as `x² + 16` when solving `(x - 4)² = 9`.

1. **Quick understanding.** Explain that squaring means multiplying `(x - 4)(x - 4)` and that the two cross terms are missing. Rewrite the line, continue solving, and submit both solutions for a check.
2. **Persistent confusion.** Say that squaring both terms is enough. When the tutor offers a numerical example, say which calculation is confusing. Work through the smaller calculation and return to the original line to repair it.

## Libraries

[Streamlit](https://streamlit.io/), [Google Gen AI SDK](https://github.com/googleapis/python-genai), [HTTPX](https://www.python-httpx.org/), [Pydantic](https://docs.pydantic.dev/), and [python-dotenv](https://github.com/theskumar/python-dotenv).
