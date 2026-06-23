"""YouTube Summarizer — Streamlit + Google Gemini."""

import os
import re
from urllib.parse import parse_qs, urlparse

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

load_dotenv()

st.set_page_config(
    page_title="BriefTube | YouTube Summarizer",
    page_icon="▶",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def extract_video_id(url: str) -> str | None:
    """Extract a video ID from standard YouTube URL forms."""
    url = url.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return url
    parsed = urlparse(url)
    if parsed.netloc in {"youtu.be", "www.youtu.be"}:
        return parsed.path.strip("/").split("/")[0] or None
    if "youtube.com" in parsed.netloc:
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [None])[0]
        match = re.match(r"^/(?:embed|shorts|live)/([A-Za-z0-9_-]{11})", parsed.path)
        return match.group(1) if match else None
    return None


def get_transcript(video_id: str) -> list[dict]:
    """Fetch English first, then any available manually/captions transcript."""
    api = YouTubeTranscriptApi()
    try:
        transcript = api.fetch(video_id, languages=["en", "en-US", "en-GB"])
    except NoTranscriptFound:
        transcript = api.fetch(video_id)
    return transcript.to_raw_data()


def format_transcript(chunks: list[dict]) -> str:
    lines = []
    for item in chunks:
        seconds = int(item["start"])
        stamp = f"{seconds // 60:02d}:{seconds % 60:02d}"
        lines.append(f"[{stamp}] {item['text']}")
    return "\n".join(lines)


def generate_summary(api_key: str, transcript: str, style: str, length: str) -> str:
    client = genai.Client(api_key=api_key)
    prompt = f"""You are an excellent editor who creates useful, faithful summaries of YouTube videos.

Summarize the following transcript in a {style.lower()} style and {length.lower()} length.
Use Markdown and follow this exact structure:

# What this video is about
Write a 2–3 sentence overview.

# Key takeaways
Give 4–7 concise bullets. Preserve important facts, names, caveats, and numbers.

# Timeline
Give 3–6 helpful timestamped moments drawn only from timestamps in the transcript, using `MM:SS — topic`.

# Bottom line
One sharp sentence explaining the video’s central message.

Do not invent information, links, or timestamps. If the transcript is uncertain, say so plainly.

Transcript:
{transcript}
"""
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.25),
    )
    return response.text


st.markdown(
    """<style>
    .stApp { background: #08111f; color: #e8eef8; }
    [data-testid="stHeader"] { background: transparent; }
    .hero { max-width: 760px; margin: 4.5rem auto 2.2rem; text-align: center; }
    .eyebrow { color: #59d6c7; font-size: .83rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
    .hero h1 { font-size: clamp(2.5rem, 7vw, 4.8rem); line-height: 1; margin: .5rem 0 .9rem; letter-spacing: -.06em; }
    .hero h1 span { color: #59d6c7; }
    .hero p { color: #aebdd1; font-size: 1.1rem; }
    .stTextInput input { border-radius: 12px; }
    .result { border: 1px solid #23334b; background: #0d1929; padding: 1.7rem 2rem; border-radius: 18px; }
    .footnote { color: #8190a5; text-align: center; font-size: .82rem; margin-top: 3.5rem; }
    </style>""",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Gemini API key",
        value=os.getenv("GEMINI_API_KEY", ""),
        type="password",
        help="Stored only for this session. You can also add it to a local .env file.",
    )
    length = st.select_slider("Summary length", options=["Short", "Medium", "Detailed"], value="Medium")
    style = st.selectbox("Summary style", ["Clear and practical", "Executive brief", "Study notes"])
    st.caption("Get a free key from Google AI Studio.")

st.markdown("""<div class="hero"><div class="eyebrow">CogNext Club VCE · GenAI Hackathon</div><h1>Get the point.<br><span>Skip the scroll.</span></h1><p>Paste a YouTube video and turn its transcript into an intelligent, useful brief in seconds.</p></div>""", unsafe_allow_html=True)

url = st.text_input("YouTube URL", placeholder="https://www.youtube.com/watch?v=...", label_visibility="collapsed")
left, center, right = st.columns([1.35, 1, 1.35])
with center:
    summarize = st.button("Summarize video  →", type="primary", use_container_width=True)

if summarize:
    video_id = extract_video_id(url)
    if not video_id:
        st.error("Please enter a valid YouTube video URL (or 11-character video ID).")
    elif not api_key:
        st.error("Add your Gemini API key in the sidebar or `GEMINI_API_KEY` to `.env`.")
    else:
        try:
            with st.status("Reading the video…", expanded=True) as status:
                st.write("Fetching the public transcript")
                transcript_chunks = get_transcript(video_id)
                transcript = format_transcript(transcript_chunks)
                st.write("Asking Gemini to create your brief")
                summary = generate_summary(api_key, transcript, style, length)
                status.update(label="Your summary is ready", state="complete", expanded=False)
            st.video(f"https://www.youtube.com/watch?v={video_id}")
            st.markdown('<div class="result">', unsafe_allow_html=True)
            st.markdown(summary)
            st.markdown("</div>", unsafe_allow_html=True)
            st.download_button("Download summary", summary, file_name="youtube-summary.md", mime="text/markdown")
            with st.expander("View transcript used for this summary"):
                st.text(transcript)
        except TranscriptsDisabled:
            st.error("This creator has disabled transcripts for this video. Try another video with captions.")
        except NoTranscriptFound:
            st.error("No transcript is available for this video. Auto-generated captions may not be ready yet.")
        except VideoUnavailable:
            st.error("YouTube says this video is unavailable. Check that the link is public and correct.")
        except Exception as error:
            st.error(f"Something went wrong: {error}")

st.markdown('<p class="footnote">Built with Streamlit, YouTube Transcript API, and Google Gemini · Made for curious people with finite time.</p>', unsafe_allow_html=True)
