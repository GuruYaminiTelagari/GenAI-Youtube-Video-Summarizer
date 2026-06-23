# BriefTube — GenAI YouTube Summarizer

A hackathon-ready Streamlit application that turns a YouTube video transcript into a crisp summary using the Google Gemini API.

## Features

- Accepts standard YouTube, Shorts, embed, and shortened links
- Pulls public captions using `youtube-transcript-api`
- Creates structured Gemini summaries with takeaways and timestamped moments
- Lets the user choose summary length and tone
- Displays the video, transcript, and a downloadable Markdown brief
- Keeps the API key local to the browser session or `.env`

## Run locally

1. Create and activate a virtual environment.
2. Install packages:

   ```bash
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set `GEMINI_API_KEY`, or paste the key in the app sidebar.
4. Start the app:

   ```bash
   streamlit run app.py
   ```

## Stack

Python · Streamlit · Google Gemini API · YouTube Transcript API

## Hackathon pitch

**BriefTube** gives busy learners and professionals the core ideas of long-form video without losing the useful details. It fetches captions from a public YouTube video, asks Gemini to identify the central argument, key insights, and useful timestamped moments, then presents the result as a readable brief.

## Notes

The source video must be publicly available and have a transcript/captions available. Generated summaries should be checked against the original video for high-stakes decisions.
