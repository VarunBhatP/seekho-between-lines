import sqlite3

import httpx
import streamlit as st
from google.genai import errors

import storage
from request_queue import RequestQueue
from tutor import Analysis, analyze_attempt, coach_student, read_followup_photo

REQUEST_ERRORS = (errors.APIError, httpx.HTTPError, ValueError, OSError, sqlite3.Error)


st.set_page_config(page_title="Between the Lines", layout="centered", initial_sidebar_state="expanded")
st.html("""
<style>
    .st-key-tutor_header {
        background: linear-gradient(115deg, #102a43, #174b52);
        color: #f6fffe;
        padding: clamp(1rem, 4vw, 2.25rem);
        border-radius: 1.25rem;
        margin-block: 0.5rem 1rem;
    }
    .st-key-tutor_header h1 {
        color: inherit;
        letter-spacing: -0.045em;
        font-size: clamp(2rem, 5vw, 3.2rem);
        line-height: 1.1;
        padding-block: 0;
    }
    .st-key-tutor_header p {
        color: #d6eeeb;
        margin-bottom: 0;
        font-size: 1rem;
    }
    .st-key-question_card [data-testid="stText"] {
        font-size: 1.12rem;
    }
    .st-key-question_card [data-testid="stText"] pre,
    .st-key-transcription [data-testid="stText"] pre {
        white-space: pre-wrap;
        overflow-wrap: anywhere;
    }
    .st-key-equation_before, .st-key-equation_after {
        min-width: 0;
    }
    .st-key-equation_before [data-testid="stCode"],
    .st-key-equation_after [data-testid="stCode"] {
        border-inline-start: 3px solid #52a39a;
        border-radius: 0.6rem;
    }
    .st-key-equation_after [data-testid="stCode"] {
        border-inline-start-color: #cc9250;
    }
    [data-testid="stChatMessage"] {
        border: 1px solid color-mix(in srgb, currentColor 16%, transparent);
        border-radius: 0.75rem;
        padding: 0.75rem 1rem;
    }
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
        background: color-mix(in srgb, #52a39a 10%, transparent);
    }
    [data-testid="stFileUploaderDropzone"] {
        border: 1px dashed color-mix(in srgb, currentColor 32%, transparent);
        border-radius: 0.75rem;
    }
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        margin-inline-start: clamp(0.5rem, 5vw, 3rem);
        background: color-mix(in srgb, currentColor 5%, transparent);
    }
    [data-testid="stChatMessage"] pre {
        white-space: pre-wrap;
        overflow-wrap: anywhere;
    }
</style>
""")


def show_error(error):
    code = getattr(error, "code", None)
    if code == 429:
        st.error("Gemini's quota or rate limit was reached. Check your Google AI Studio limits and try again later.")
    elif code == 503:
        st.error("Gemini is temporarily unavailable. Wait a moment, then try again.")
    elif isinstance(error, httpx.TimeoutException) or code in (408, 504):
        st.error("Gemini took too long to respond. Please send your request again.")
    elif code in (401, 403) or (code == 400 and "API_KEY_INVALID" in str(error)):
        st.error("Gemini rejected the credentials or project access. Check that .env contains an API key from Google AI Studio and that the project has access to the model.")
    elif isinstance(error, sqlite3.Error):
        st.error("Could not access the local chat database. Check that this project folder is writable.")
    elif isinstance(error, ValueError):
        st.error(str(error))
    else:
        st.error("Could not reach Gemini or complete the request. Check your connection and API key, then try again.")


@st.cache_resource
def get_request_queue():
    return RequestQueue()


def submit_request(kind, task, *args, preview=None, **kwargs):
    try:
        future = get_request_queue().submit(task, *args, **kwargs)
    except ValueError as error:
        show_error(error)
    else:
        st.session_state.pending_request = (kind, future)
        st.session_state.pending_message = preview
        st.rerun()


@st.fragment(run_every=0.5)
def show_pending_request():
    kind, future = st.session_state.pending_request
    if future.done():
        st.rerun()
    if kind == "analysis":
        st.info("Checking your notebook…")
    else:
        st.info("Working on your reply…")


def prepare_reply(analysis, history, reply, evidence, image):
    if image:
        photo = read_followup_photo(image)
        if not photo.readable or not photo.transcription.strip():
            raise ValueError("I couldn't read the new work clearly. Try a clearer photo or type the line.")
        reply = "\n".join(filter(None, (reply, "From your photo: " + photo.transcription)))
    feedback, evidence = coach_student(analysis, history, reply, evidence)
    return len(history), reply, feedback, evidence


pending = st.session_state.get("pending_request")
if pending and pending[1].done():
    kind, future = st.session_state.pop("pending_request")
    st.session_state.pop("pending_message", None)
    try:
        result = future.result()
        attempt_id = st.session_state.get("attempt_id")
        if kind == "analysis":
            st.session_state.attempt_id = storage.save_attempt(
                result.question, result.model_dump_json(), result.opening, attempt_id,
            )
        else:
            position, reply, feedback, evidence = result
            storage.save_reply(
                attempt_id, position, reply, feedback.message, feedback.finished, evidence,
            )
    except REQUEST_ERRORS as error:
        show_error(error)
    except Exception:
        st.error("The tutor couldn't finish this request. Please try again.")
    pending = None


try:
    storage.initialize()
    saved = storage.list_attempts()
    attempt_id = st.session_state.get("attempt_id")
    active = storage.load_attempt(attempt_id) if attempt_id is not None else None
except sqlite3.Error as error:
    show_error(error)
    st.stop()

if active is None:
    st.session_state.pop("attempt_id", None)

with st.sidebar:
    if st.button("New attempt", type="primary", use_container_width=True, disabled=bool(pending)):
        st.session_state.pop("attempt_id", None)
        st.rerun()
    st.divider()
    st.subheader("Saved chats")
    if not saved:
        st.caption("Your attempts will appear here.")
    for item in saved:
        label = item["question"] or "Unreadable attempt"
        label = " ".join(label.split())
        label = label[:64] + "…" if len(label) > 64 else label
        status = "Checked" if item["finished"] else "In progress"
        if st.button(
            f'{item["id"]} · {label}', key=f'open_{item["id"]}', use_container_width=True,
            disabled=bool(pending) or item["id"] == attempt_id,
            help=f'Attempt {item["id"]} · {status} · {item["updated_at"]} UTC',
        ):
            st.session_state.attempt_id = item["id"]
            st.rerun()
    if active and not pending:
        with st.popover("Delete this chat"):
            st.write("This removes the saved attempt and all its messages from this computer.")
            if st.button("Delete saved chat"):
                try:
                    storage.delete_attempt(attempt_id)
                except sqlite3.Error as error:
                    show_error(error)
                else:
                    st.session_state.pop("attempt_id", None)
                    st.rerun()

with st.container(key="tutor_header"):
    st.title("Between the Lines", anchor=False)
    if active is None:
        st.write("Find the step where your maths went off track.")

if pending and pending[0] == "analysis":
    show_pending_request()

if active is None:
    with st.form("upload", clear_on_submit=False):
        st.subheader("Upload your work")
        st.write("Include the question and the steps you’ve tried. You can send one or two photos.")
        pages = st.file_uploader(
            "Question and handwritten work, in page order",
            type=["png", "jpg", "jpeg"],
            accept_multiple_files=True,
            label_visibility="collapsed",
        )
        submitted = st.form_submit_button("Check my work", type="primary", disabled=bool(pending))

    if submitted:
        if not 1 <= len(pages) <= 2:
            st.warning("Choose one or two photos for this attempt.")
        elif sum(page.size for page in pages) > 12_000_000:
            st.warning("Choose photos under 12 MB combined.")
        else:
            submit_request("analysis", analyze_attempt, [(page.getvalue(), page.type) for page in pages])
    st.stop()

attempt, history = active
analysis = Analysis.model_validate_json(attempt["analysis"])
if analysis.question:
    with st.container(border=True, key="question_card"):
        st.markdown("**Question**")
        st.text(analysis.question)

if analysis.status != "unclear":
    index = analysis.focus_index
    st.subheader("The jump to look at")
    before, after = st.columns(2)
    with before.container(border=True, key="equation_before"):
        st.caption("Before")
        st.code(analysis.steps[index - 1] if index else analysis.question, language=None, wrap_lines=True)
    with after.container(border=True, key="equation_after"):
        st.caption("Your next line")
        st.code(analysis.steps[index], language=None, wrap_lines=True)

if analysis.steps:
    with st.container(key="transcription"):
        with st.expander("Read the full transcription"):
            st.text("\n".join(f"{index}. {step}" for index, step in enumerate(analysis.steps, 1)))

st.subheader("Tutor chat")
for turn in history:
    with st.chat_message(turn["role"]):
        st.text(turn["content"])

if pending and pending[0] == "reply":
    with st.chat_message("user"):
        st.text(st.session_state.get("pending_message") or "Checking submitted work…")
    with st.chat_message("assistant"):
        show_pending_request()

if analysis.status == "unclear":
    with st.form("replace_unreadable"):
        replacement = st.file_uploader("Upload a clearer photo", type=["png", "jpg", "jpeg"])
        if st.form_submit_button("Check the new photo", disabled=bool(pending)) and replacement:
            if replacement.size > 12_000_000:
                st.warning("Choose a photo under 12 MB.")
            else:
                submit_request("analysis", analyze_attempt, [(replacement.getvalue(), replacement.type)])
    with st.form("clarify"):
        confirmed = st.text_area(
            "Confirm the question and your written steps",
            value="\n".join([analysis.question, *analysis.steps]).strip(),
        )
        if st.form_submit_button("Check the confirmed text", disabled=bool(pending)) and confirmed.strip():
            submit_request("analysis", analyze_attempt, confirmed_text=confirmed.strip())
else:
    if attempt["finished"]:
        st.success("Your final answer has been checked.")
    submission = st.chat_input(
        "Explain your step or attach a photo",
        key=f"reply_{attempt_id}",
        accept_file=True,
        file_type=["png", "jpg", "jpeg"],
        disabled=bool(pending),
    )
    if submission:
        reply = submission.text.strip()
        page = submission.files[0] if submission.files else None
        if page and page.size > 12_000_000:
            st.warning("Choose a photo under 12 MB.")
            st.stop()
        if reply or page:
            image = (page.getvalue(), page.type) if page else None
            preview = "\n".join(filter(None, (reply, "Attached a photo" if page else "")))
            submit_request(
                "reply", prepare_reply, analysis, history, reply, attempt["evidence"], image,
                preview=preview,
            )
