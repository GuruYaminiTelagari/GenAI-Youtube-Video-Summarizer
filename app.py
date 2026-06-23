"""YouTube Video Summarizer and transcript-grounded chatbot."""

import os
import re
from urllib.parse import parse_qs, urlparse

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import NoTranscriptFound, TranscriptsDisabled, VideoUnavailable

load_dotenv()

st.set_page_config(
    page_title="YouTube Video Summarizer",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

SUMMARY_PROMPT = """You are an expert summarizer of YouTube videos. Create a concise, easy-to-read summary of this video transcript in no more than 250 words. Focus on the main arguments, key points, and overall takeaways. Structure it with a brief overview followed by clear bullet points. Do not include personal opinions or facts absent from the video.

Video transcript:
"""

CHAT_PROMPT = """You are a helpful assistant for a YouTube video. Answer the user's question using only the video content below. Never invent facts. If the answer is not in the video, say that clearly. Refer to it as "the video", not "the transcript".

Video content:
---
{transcript}
---

Conversation so far:
{history}

User question: {question}
"""


def get_secret_api_key() -> str:
    """Read a key from .env first, then Streamlit's secrets file."""
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if key:
        return key
    try:
        return st.secrets.get("GOOGLE_API_KEY", st.secrets.get("GEMINI_API_KEY", ""))
    except Exception:
        return ""


def get_video_id(youtube_url: str) -> str | None:
    """Extract the ID from standard, shortened, Shorts, and embed YouTube URLs."""
    value = youtube_url.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value
    parsed = urlparse(value)
    if parsed.netloc.lower() in {"youtu.be", "www.youtu.be"}:
        return parsed.path.strip("/").split("/")[0] or None
    if "youtube.com" in parsed.netloc.lower():
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [None])[0]
        match = re.match(r"^/(?:embed|shorts|live)/([A-Za-z0-9_-]{11})", parsed.path)
        return match.group(1) if match else None
    return None


def get_transcript_text(video_id: str) -> tuple[str, bool]:
    """Get an English transcript when available, falling back to any transcript."""
    api = YouTubeTranscriptApi()
    try:
        fetched = api.fetch(video_id, languages=["en", "en-US", "en-GB"])
    except NoTranscriptFound:
        fetched = api.fetch(video_id)
    raw_items = fetched.to_raw_data()
    transcript = "\n".join(
        f"[{int(item['start']) // 60:02d}:{int(item['start']) % 60:02d}] {item['text']}"
        for item in raw_items
    )
    # The package does not consistently expose this field across versions.
    return transcript, bool(getattr(fetched, "is_generated", False))


def ask_gemini(api_key: str, prompt: str) -> str:
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.25),
    )
    if not response.text:
        raise ValueError("Gemini did not return any text for this request.")
    return response.text


def reset_video_state() -> None:
    st.session_state.summary = None
    st.session_state.transcript = None
    st.session_state.video_id = None
    st.session_state.messages = []


for key, default in {"summary": None, "transcript": None, "video_id": None, "messages": []}.items():
    if key not in st.session_state:
        st.session_state[key] = default

default_key = get_secret_api_key()
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Gemini API key",
        value=default_key,
        type="password",
        help="Use `.env` (GEMINI_API_KEY) or `.streamlit/secrets.toml` (GOOGLE_API_KEY) to avoid pasting it each time.",
    )
    st.caption("Your key is only used to make Gemini requests and is not stored by the app.")

st.title("🎬 YouTube Video Summarizer & Interactive Chatbot")
st.markdown(
    "Transform public YouTube videos into interactive learning tools. Get a concise summary, "
    "then ask specific questions about what the video says."
)

st.header("1. Analyze a video")
youtube_url = st.text_input(
    "Enter a YouTube video URL",
    placeholder="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
)

if st.button("Analyze video", type="primary"):
    video_id = get_video_id(youtube_url)
    if not video_id:
        st.error("Enter a valid YouTube URL or an 11-character video ID.")
    elif not api_key:
        st.error("Add your Gemini API key in the sidebar, `.env`, or Streamlit secrets.")
    else:
        try:
            with st.status("Analyzing the video…", expanded=True) as status:
                st.write("Fetching public captions")
                transcript, is_generated = get_transcript_text(video_id)
                st.write("Creating the summary with Gemini")
                summary = ask_gemini(api_key, SUMMARY_PROMPT + transcript)
                reset_video_state()
                st.session_state.summary = summary
                st.session_state.transcript = transcript
                st.session_state.video_id = video_id
                status.update(label="Analysis complete", state="complete", expanded=False)
            if is_generated:
                st.info("🤖 This video uses auto-generated captions, so wording may be imperfect.")
            else:
                st.success("Analysis complete! You can now chat with the video.")
        except TranscriptsDisabled:
            st.error("This creator has disabled captions for this video.")
        except (NoTranscriptFound, VideoUnavailable):
            st.error("A usable transcript could not be found. Try a public video with captions.")
        except Exception as error:
            st.error(f"Could not analyze this video: {error}")

if st.session_state.summary:
    st.divider()
    st.video(f"https://www.youtube.com/watch?v={st.session_state.video_id}")
    st.header("2. Video summary")
    st.info(st.session_state.summary)
    st.download_button("Download summary", st.session_state.summary, "youtube-summary.md", "text/markdown")

    st.header("3. Chat with the video")
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if question := st.chat_input("Ask a question about the video…"):
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Thinking…"):
                try:
                    history = "\n".join(
                        f"{message['role'].title()}: {message['content']}"
                        for message in st.session_state.messages[:-1]
                    ) or "No previous messages."
                    answer = ask_gemini(
                        api_key,
                        CHAT_PROMPT.format(
                            transcript=st.session_state.transcript,
                            history=history,
                            question=question,
                        ),
                    )
                    st.markdown(answer)
                    st.session_state.messages.append({"role": "assistant", "content": answer})
                except Exception as error:
                    st.error(f"The AI response failed: {error}")
