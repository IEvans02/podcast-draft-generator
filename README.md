# Podcast Weekly Draft Generator

Simmons & Schmid | Aggregates AI/marketing content sources and generates a weekly podcast draft for review.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Cloud

1. Create a new repo on GitHub and push this folder
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Sign in and click **New app**
4. Select your repo and set:
   - **Main file path:** `app.py`
   - **Python version:** 3.10 or 3.11
5. Add secrets (Settings → Secrets):
   ```
   OPENAI_API_KEY = "sk-..."
   ```
6. Deploy

Free tier is fine for the pilot. The app sleeps when idle and wakes on visit.
