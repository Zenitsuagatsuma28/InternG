from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
import os, re, joblib, pytesseract, io, requests
from bs4 import BeautifulSoup
from PIL import Image
from fpdf import FPDF

app = Flask(__name__)

# ---------- CONFIG ----------
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# 🧠 Update this path to where Tesseract is installed
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ---------- LOAD MODEL ----------
model = joblib.load("model/fake_job_model.pkl")
vectorizer = joblib.load("model/tfidf_vectorizer.pkl")

# ---------- HELPERS ----------
def clean_text(t):
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"http\S+", "", t)
    t = re.sub(r"[^A-Za-z0-9\s.,!?]", "", t)
    return t.strip()

def detect_patterns(t):
    pats = [
        r"no experience required", r"urgent", r"quick money", r"immediate start",
        r"registration fee", r"certificate fee", r"bank details", r"credit card", r"send money"
    ]
    return [p for p in pats if re.search(p, t, re.I)]

def analyze_salary(t):
    return "⚠️ Possible unrealistic salary detected" if re.search(r"\$ ?\d{2,}", t) else "✅ Salary looks normal"

def analyze_quality(t):
    s = len(re.findall(r"(responsibilit(y|ies)|requirement|skill|qualification|experience)", t, re.I))
    return "✅ Professional internship" if s >= 3 else ("⚠️ Poorly described internship" if s == 0 else "ℹ️ Moderate description quality")

def analyze_interview(t):
    return "🚨 Suspicious interview process" if re.search(r"no interview|required immediately|instant hiring", t, re.I) else "✅ Standard interview process"

def predict_fake(text):
    cleaned = clean_text(text)
    X = vectorizer.transform([cleaned])
    pred = model.predict(X)[0]
    prob = model.predict_proba(X)[0]
    conf = round(max(prob) * 100, 2)
    result = "🚨 FAKE INTERNSHIP DETECTED" if pred == 1 else "✅ Legitimate Internship Posting"
    return {
        "result": result,
        "confidence_score": conf,
        "word_count": len(cleaned.split()),
        "pattern_matches": detect_patterns(cleaned),
        "salary_analysis": analyze_salary(cleaned),
        "job_quality_score": analyze_quality(cleaned),
        "interview_analysis": analyze_interview(cleaned)
    }

# ---------- ROUTES ----------
@app.route("/")
def home():
    translations = {
        "title": "InternGuard – AI Internship Fraud Detection",
        "tagline": "Analyze internship postings for potential fraud using AI.",
        "job_detection": "Internship Detection",
        "company_search": "Company Search",
        "job_analysis": "Analyze Internship Posting",
        "analysis_desc": "Detect potential scams or fake internship listings using AI & ML.",
        "direct_text": "Direct Text",
        "url_extraction": "URL Extraction",
        "paste_placeholder": "Paste the internship posting text here...",
        "analyze_btn": "Analyze Internship Posting",
        "url_placeholder": "Enter internship posting URL...",
        "extract_btn": "Extract & Analyze",
        "results": "Analysis Results",
        "salary_analysis": "Salary Range Analysis",
        "job_quality": "Internship Description Quality",
        "interview_analysis": "Interview Process Analysis",
        "export_pdf": "Export Report as PDF",
        "company_database": "Company Fraud Database",
        "company_desc": "Search for companies and check fraud risk level.",
        "company_placeholder": "Enter company name...",
        "search_btn": "Search",
        "company_info": "Company Information",
        "analyzing": "Analyzing... Please wait.",
    }
    return render_template("index.html", translations=translations)

# ---------- Text Detection ----------
@app.route("/detect", methods=["POST"])
def detect():
    text = request.get_json().get("text", "").strip()
    if not text:
        return jsonify({"error": "No text provided"}), 400
    return jsonify(predict_fake(text))

# ---------- URL Extraction ----------
@app.route("/extract_url", methods=["POST"])
def extract_url():
    data = request.get_json()
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400
    try:
        response = requests.get(url, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")
        for script in soup(["script", "style", "noscript"]):
            script.decompose()
        text = " ".join(soup.stripped_strings)
        text = clean_text(text)
        if len(text.split()) < 50:
            return jsonify({"error": "Insufficient content extracted"}), 400
        res = predict_fake(text)
        return jsonify({"text": text[:1000], **res})
    except Exception as e:
        return jsonify({"error": f"Failed to extract text: {e}"}), 500

# ---------- Image Upload ----------
@app.route("/upload_image", methods=["POST"])
def upload_image():
    if "image" not in request.files:
        return jsonify({"error": "No image uploaded"}), 400
    f = request.files["image"]
    if f.filename == "":
        return jsonify({"error": "No selected file"}), 400
    path = os.path.join(app.config["UPLOAD_FOLDER"], secure_filename(f.filename))
    f.save(path)
    try:
        text = pytesseract.image_to_string(Image.open(path))
        text = clean_text(text)
        if not text:
            return jsonify({"error": "No readable text found"}), 400
        res = predict_fake(text)
        os.remove(path)
        return jsonify({"text_extracted": text[:400], **res})
    except Exception as e:
        return jsonify({"error": f"OCR failed: {e}"}), 500

# ---------- PDF Export ----------
@app.route("/export_pdf", methods=["POST"])
def export_pdf():
    try:
        data = request.get_json().get("analysis_data")
        if not data:
            return jsonify({"error": "No analysis data provided"}), 400

        def sanitize_text(value):
            """Remove emojis and non-ASCII characters for PDF safety"""
            if not isinstance(value, str):
                return str(value)
            return value.encode("ascii", "ignore").decode("ascii")

        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", "B", 16)
        pdf.cell(0, 10, "InternGuard - Internship Analysis Report", ln=True, align="C")
        pdf.ln(8)

        # Section: Summary
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "Summary", ln=True)
        pdf.set_font("Arial", "", 11)
        pdf.multi_cell(0, 8, f"Result: {sanitize_text(data.get('result', 'N/A'))}")
        pdf.multi_cell(0, 8, f"Confidence: {sanitize_text(data.get('confidence_score', 'N/A'))}%")
        pdf.ln(5)

        # Section: AI Analysis
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "AI-Powered Analysis", ln=True)
        pdf.set_font("Arial", "", 11)
        pdf.multi_cell(0, 8, f"Salary Analysis: {sanitize_text(data.get('salary_analysis', 'N/A'))}")
        pdf.multi_cell(0, 8, f"Job Quality: {sanitize_text(data.get('job_quality_score', 'N/A'))}")
        pdf.multi_cell(0, 8, f"Interview Analysis: {sanitize_text(data.get('interview_analysis', 'N/A'))}")
        pdf.ln(5)

        # Suspicious Patterns
        if data.get("pattern_matches"):
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Suspicious Patterns Detected", ln=True)
            pdf.set_font("Arial", "", 11)
            for p in data["pattern_matches"]:
                pdf.multi_cell(0, 8, f"- {sanitize_text(p)}")
            pdf.ln(5)

        # Other Details
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "Additional Details", ln=True)
        pdf.set_font("Arial", "", 11)
        pdf.multi_cell(0, 8, f"Words Analyzed: {sanitize_text(data.get('word_count', 'N/A'))}")

        # ✅ Correct way to write PDF to memory
        pdf_bytes = pdf.output(dest="S").encode("latin-1")
        pdf_buffer = io.BytesIO(pdf_bytes)

        return send_file(
            pdf_buffer,
            as_attachment=True,
            download_name="InternGuard_Report.pdf",
            mimetype="application/pdf"
        )

    except Exception as e:
        return jsonify({"error": f"Failed to generate PDF: {str(e)}"}), 500


# ---------- MAIN ----------
if __name__ == "__main__":
    app.run(debug=True)
