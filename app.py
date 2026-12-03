import httpx
import streamlit as st
from google.genai import errors

from tutor import analyze_attempt, coach_student, read_followup_photo

REQUEST_ERRORS = (errors.APIError, httpx.HTTPError, ValueError, OSError)


st.set_page_config(page_title="Between the Lines", layout="centered")
st.title("Between the Lines")
st.write("Upload your maths question and your work. We'll look at how you got from one line to the next.")


def show_error(error):
    code = getattr(error, "code", None)
    if code == 429:
        st.error("Gemini's quota or rate limit was reached. Check your Google AI Studio limits and try again later.")
    elif code == 503:
        st.error("Gemini is temporarily unavailable. Wait a moment, then try again.")
    elif code in (401, 403) or (code == 400 and "API_KEY_INVALID" in str(error)):
        st.error("Gemini rejected the credentials or project access. Check that .env contains an API key from Google AI Studio and that the project has access to the model.")
    elif isinstance(error, ValueError):
        st.error(str(error))
    else:
        st.error("Could not reach Gemini or complete the request. Check your connection and API key, then try again.")


def start_attempt(images=(), confirmed_text=""):
    with st.spinner("Reading the question and checking your steps…"):
        analysis = analyze_attempt(images, confirmed_text)
    st.session_state.analysis = analysis
    st.session_state.history = [{"role": "assistant", "content": analysis.opening}]
    st.session_state.finished = False
    st.session_state.previous_evidence = None


if "analysis" not in st.session_state:
    with st.form("upload", clear_on_submit=False):
        pages = st.file_uploader(
            "Question and handwritten work, in page order",
            type=["png", "jpg", "jpeg"],
            accept_multiple_files=True,
        )
        submitted = st.form_submit_button("Check my work", type="primary")

    if submitted:
        if not 1 <= len(pages) <= 2:
            st.warning("Choose one or two photos for this attempt.")
        elif sum(page.size for page in pages) > 12_000_000:
            st.warning("Choose photos under 12 MB combined.")
        else:
            try:
                start_attempt([(page.getvalue(), page.type) for page in pages])
            except REQUEST_ERRORS as error:
                show_error(error)
            else:
                st.rerun()
    st.stop()

if st.button("Start a new attempt"):
    del st.session_state.analysis
    st.rerun()

analysis = st.session_state.analysis
if analysis.question:
    st.subheader("Question")
    st.text(analysis.question)

if analysis.status != "unclear":
    index = analysis.focus_index
    st.subheader("The jump to look at")
    before, after = st.columns(2)
    before.caption("Before")
    before.code(analysis.steps[index - 1] if index else analysis.question, language=None)
    after.caption("Your next line")
    after.code(analysis.steps[index], language=None)

if analysis.steps:
    with st.expander("Read the full transcription"):
        st.text("\n".join(f"{index}. {step}" for index, step in enumerate(analysis.steps, 1)))

for turn in st.session_state.history:
    with st.chat_message(turn["role"]):
        st.text(turn["content"])

if analysis.status == "unclear":
    with st.form("replace_unreadable"):
        replacement = st.file_uploader("Upload a clearer photo", type=["png", "jpg", "jpeg"])
        if st.form_submit_button("Check the new photo") and replacement:
            if replacement.size > 12_000_000:
                st.warning("Choose a photo under 12 MB.")
            else:
                try:
                    start_attempt([(replacement.getvalue(), replacement.type)])
                except REQUEST_ERRORS as error:
                    show_error(error)
                else:
                    st.rerun()
    with st.form("clarify"):
        confirmed = st.text_area(
            "Confirm the question and your written steps",
            value="\n".join([analysis.question, *analysis.steps]).strip(),
        )
        if st.form_submit_button("Check the confirmed text") and confirmed.strip():
            try:
                start_attempt(confirmed_text=confirmed.strip())
            except REQUEST_ERRORS as error:
                show_error(error)
            else:
                st.rerun()
else:
    if st.session_state.finished:
        st.success("Your final answer has been checked.")
    with st.form(f"reply_{len(st.session_state.history)}"):
        reply = st.text_input("Your explanation or next line")
        page = st.file_uploader("Attach a photo of your new work (optional)", type=["png", "jpg", "jpeg"])
        sent = st.form_submit_button("Send", type="primary")
    if sent and (reply.strip() or page):
        if page and page.size > 12_000_000:
            st.warning("Choose a photo under 12 MB.")
            st.stop()
        try:
            with st.spinner("Thinking about your reply…"):
                latest_work = reply.strip()
                if page:
                    photo = read_followup_photo((page.getvalue(), page.type))
                    if not photo.readable or not photo.transcription.strip():
                        st.warning("I couldn't read the new work clearly. Try a clearer photo or type the line.")
                        st.stop()
                    latest_work = "\n".join(filter(None, (latest_work, "From your photo: " + photo.transcription)))
                feedback, evidence = coach_student(
                    analysis,
                    st.session_state.history,
                    latest_work,
                    st.session_state.get("previous_evidence"),
                )
        except REQUEST_ERRORS as error:
            show_error(error)
        else:
            st.session_state.history.extend([
                {"role": "user", "content": latest_work},
                {"role": "assistant", "content": feedback.message},
            ])
            st.session_state.finished = feedback.finished
            st.session_state.previous_evidence = evidence
            st.rerun()
