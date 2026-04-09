# CV Tailor for Everyone

A browser-based CV tailoring tool powered by Google Gemini. Upload your own resume versions, paste a job description, and get a fully tailored, ATS-optimised Word document in seconds.

## What it does

1. **Upload your resumes** — provide multiple `.docx` versions of your CV (different focuses, different roles). The more versions, the better the synthesis.
2. **Fetch or paste a job description** — paste text directly or drop in a URL (LinkedIn, Glassdoor, company careers pages, etc.) and the app fetches and cleans it automatically.
3. **Generate** — Gemini reads all your resumes as equal sources and synthesises the strongest, most relevant bullets for the specific role.
4. **Review the Positioning Report** — see which JD requirements were found in your resumes vs. which were bridged with adjacent experience.
5. **Refine via chat** — ask for changes in plain English. Every updated version can be downloaded.

## How it's different from the original CV Tailor

| Feature | cv-tailor (original) | cv-tailor-for-everyone |
|---|---|---|
| Resume source | Pre-loaded (fixed user) | User uploads their own |
| Multi-user | No | Yes (session-isolated) |
| Personal data in repo | Yes | None |
| Max resumes | 27 (fixed) | Up to 25 (uploaded) |

## Setup

### 1. Clone & install

```bash
git clone https://github.com/serhose/Claude-Test.git
cd Claude-Test/cv-tailor-for-everyone
pip install -r requirements.txt
```

### 2. Set your API key

```bash
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY
```

Get a free Gemini API key at [aistudio.google.com](https://aistudio.google.com/app/apikey).

### 3. Run locally

```bash
python app.py
```

Open [http://127.0.0.1:5001](http://127.0.0.1:5001) in your browser.

> The app runs on port **5001** by default to avoid clashing with the original cv-tailor (port 5000).

## Deploy to Render

1. Create a new **Web Service** on [render.com](https://render.com)
2. Connect your GitHub repo, set root directory to `cv-tailor-for-everyone`
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app --timeout 120 --workers 1`
5. Add environment variable: `GEMINI_API_KEY = your-key-here`

## File structure

```
cv-tailor-for-everyone/
├── app.py              # Flask routes & session management
├── ai_matcher.py       # Gemini prompts for generation & refinement
├── cv_template.py      # Word document renderer (python-docx)
├── resume_loader.py    # Extracts text from uploaded .docx files
├── templates/
│   └── index.html      # Single-page UI
├── requirements.txt
├── Procfile            # For Render / Heroku deployment
├── .env.example        # API key template
├── .gitignore
└── README.md
```

## Architecture notes

- **No files written to disk** — uploaded resumes are read into memory and stored in a server-side session dict keyed by a UUID cookie. Nothing is persisted between server restarts.
- **Session isolation** — each browser session has its own resume pool and CV state; users cannot see each other's data.
- **In-memory state** — if the server restarts (e.g. Render free tier spin-down), the session resets and the user must re-upload their resumes.
- **Output format** — `.docx` Word file, downloaded directly in the browser.
- **AI model** — `gemini-2.5-flash` (fast, generous free tier).

## Limitations

- `.docx` only — PDF resumes are not supported for upload.
- Free-tier Render instances spin down after inactivity; the first request after spin-down is slow (~30s).
- Max 25 resume files per session.
- No user accounts or persistent storage — everything resets on server restart.

## Privacy

- Your uploaded resumes and job descriptions are sent to the Google Gemini API for processing.
- No data is stored on disk or in a database.
- See [Google's AI privacy policy](https://policies.google.com/privacy) for how Gemini handles data.
