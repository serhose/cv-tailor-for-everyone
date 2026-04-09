"""
Flask app — CV Tailor for Everyone

Routes:
  GET  /              → UI
  POST /upload        → upload resume files, store in session
  GET  /upload-status → return list of uploaded resume filenames
  POST /scrape        → fetch & clean a job posting URL
  POST /generate      → tailor CV from uploaded resumes + JD
  GET  /download      → serve latest CV as .docx
  POST /refine        → refine stored CV via chat
  POST /clear         → clear session resumes and CV state
"""

import io
import uuid
import requests as http_requests
from bs4 import BeautifulSoup
from flask import Flask, request, render_template, send_file, jsonify, session

from resume_loader import load_resumes
from ai_matcher import tailor_cv, refine_cv
from cv_template import render_cv

app = Flask(__name__)
app.secret_key = "change-this-in-production"
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB max request

# In-memory session store: {session_id: {"resumes": {name: text}, "cv_data": ..., "docx_bytes": ...}}
_sessions: dict[str, dict] = {}

MAX_RESUMES = 25
ALLOWED_EXT = {".docx"}


def get_session_id() -> str:
    if "sid" not in session:
        session["sid"] = str(uuid.uuid4())
    return session["sid"]


def get_state(sid: str) -> dict:
    if sid not in _sessions:
        _sessions[sid] = {"resumes": {}, "cv_data": None, "docx_bytes": None}
    return _sessions[sid]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    sid = get_session_id()
    state = get_state(sid)

    files = request.files.getlist("resumes")
    if not files:
        return jsonify({"error": "No files received."}), 400

    added = []
    errors = []

    for f in files:
        name = f.filename or ""
        ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in ALLOWED_EXT:
            errors.append(f"{name}: only .docx files are supported.")
            continue
        if len(state["resumes"]) >= MAX_RESUMES:
            errors.append(f"{name}: maximum of {MAX_RESUMES} resumes reached.")
            break
        try:
            data = f.read()
            loaded = load_resumes([(name, data)])
            state["resumes"].update(loaded)
            added.append(name)
        except Exception as e:
            errors.append(f"{name}: {str(e)}")

    return jsonify({
        "added": added,
        "errors": errors,
        "total": len(state["resumes"]),
        "files": list(state["resumes"].keys()),
    })


@app.route("/upload-status")
def upload_status():
    sid = get_session_id()
    state = get_state(sid)
    return jsonify({"total": len(state["resumes"]), "files": list(state["resumes"].keys())})


@app.route("/scrape", methods=["POST"])
def scrape():
    data = request.get_json()
    url = (data or {}).get("url", "").strip()
    if not url:
        return jsonify({"error": "URL is required."}), 400
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        }
        resp = http_requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
    except http_requests.exceptions.Timeout:
        return jsonify({"error": "The page took too long to load."}), 504
    except http_requests.exceptions.RequestException as e:
        return jsonify({"error": f"Could not fetch URL: {str(e)}"}), 502

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer",
                     "aside", "noscript", "iframe", "svg"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    cleaned = "\n".join(lines)

    if len(cleaned) < 100:
        return jsonify({"error": "Could not extract readable text from this page."}), 422

    return jsonify({"text": cleaned[:8000]})


@app.route("/generate", methods=["POST"])
def generate():
    sid = get_session_id()
    state = get_state(sid)

    if not state["resumes"]:
        return jsonify({"error": "Please upload at least one resume before generating."}), 400

    job_description = request.form.get("job_description", "").strip()
    if not job_description:
        return jsonify({"error": "Job description cannot be empty."}), 400
    if len(job_description) < 50:
        return jsonify({"error": "Job description seems too short. Please paste the full text."}), 400

    user_notes = request.form.get("user_notes", "").strip()

    try:
        tailored_data, gap_report = tailor_cv(job_description, user_notes, state["resumes"])
        docx_bytes = render_cv(tailored_data)
    except ValueError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": f"Unexpected error: {str(e)}"}), 500

    state["cv_data"]    = tailored_data
    state["docx_bytes"] = docx_bytes

    return jsonify({"ready": True, "gap_report": gap_report})


@app.route("/download")
def download():
    sid = get_session_id()
    state = get_state(sid)
    if not state["docx_bytes"]:
        return jsonify({"error": "No CV generated yet."}), 404

    name = (state.get("cv_data") or {}).get("personal", {}).get("name", "CV")
    safe_name = "_".join(name.split()) + "_CV.docx"

    return send_file(
        io.BytesIO(state["docx_bytes"]),
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        as_attachment=True,
        download_name=safe_name,
    )


@app.route("/refine", methods=["POST"])
def refine():
    sid = get_session_id()
    state = get_state(sid)

    if not state["cv_data"]:
        return jsonify({"error": "Generate a CV first before refining."}), 400

    data = request.get_json()
    user_message = (data or {}).get("message", "").strip()
    if not user_message:
        return jsonify({"error": "Message cannot be empty."}), 400

    try:
        updated_cv, reply = refine_cv(state["cv_data"], user_message, state["resumes"])
        docx_bytes = render_cv(updated_cv)
    except ValueError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": f"Unexpected error: {str(e)}"}), 500

    state["cv_data"]    = updated_cv
    state["docx_bytes"] = docx_bytes

    return jsonify({"reply": reply, "ready": True})


@app.route("/clear", methods=["POST"])
def clear():
    sid = get_session_id()
    _sessions[sid] = {"resumes": {}, "cv_data": None, "docx_bytes": None}
    return jsonify({"ok": True})


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5001))
    app.run(debug=False, host="0.0.0.0", port=port)
