from flask import Flask, request, jsonify, Response, send_file
from flask_cors import CORS
from bson import ObjectId
from io import StringIO
import csv
import json
import io

# ---- PDF / WORD ----
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from docx import Document

# ---- DB ----
from db import users, rfps_collection, products_collection

# ---- AGENTS ----
from agents.sales_agent import process_rfp_url
from agents.technical_agent import match_rfp_with_products
from agents.orchestrator import execute_rfp_workflow


# =========================================================
# FLASK APP
# =========================================================
app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": ["http://localhost:5173"]}})


# =========================================================
# HEALTH CHECK
# =========================================================
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


# =========================================================
# AUTH
# =========================================================
@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email = data.get("email")
    password = data.get("password")
    role = data.get("role")

    if not email or not password or not role:
        return jsonify({"message": "Missing fields"}), 400

    user = users.find_one({"email": email})

    if not user:
        result = users.insert_one(
            {"email": email, "password": password, "role": role}
        )
        user_id = str(result.inserted_id)
    else:
        if user.get("password") != password or user.get("role") != role:
            return jsonify({"message": "Invalid credentials"}), 401
        user_id = str(user["_id"])

    return jsonify({"user": {"id": user_id, "email": email, "role": role}})


# =========================================================
# RFP LIST & DETECT
# =========================================================
@app.route("/rfps", methods=["GET"])
def list_rfps():
    all_docs = list(rfps_collection.find().sort("created_at", -1))
    unique_by_url = {}

    for doc in all_docs:
        key = doc.get("url") or str(doc["_id"])
        if key not in unique_by_url:
            doc["_id"] = str(doc["_id"])
            unique_by_url[key] = doc

    return jsonify(list(unique_by_url.values()))


@app.route("/rfps/detect", methods=["POST"])
def detect_rfp():
    data = request.get_json()
    if not data or "url" not in data:
        return jsonify({"error": "URL missing"}), 400

    try:
        rfp_doc = process_rfp_url(data["url"])
        if "_id" in rfp_doc:
            rfp_doc["_id"] = str(rfp_doc["_id"])
        return jsonify(rfp_doc), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =========================================================
# CATALOG UPLOAD
# =========================================================
def _guess_column(headers, keywords):
    for h in headers or []:
        if h and any(k in h.lower() for k in keywords):
            return h
    return None


@app.route("/catalog/upload", methods=["POST"])
def upload_catalog():
    replace_mode = request.args.get("replace", "false").lower() == "true"
    file = request.files.get("file")

    if replace_mode and not file:
        products_collection.delete_many({})
        return jsonify({"inserted": 0, "total_products": 0}), 201

    if not file:
        return jsonify({"error": "No file uploaded"}), 400

    try:
        content = file.stream.read().decode("utf-8", errors="ignore")
        reader = csv.DictReader(StringIO(content))
        headers = reader.fieldnames or []

        sku_col = _guess_column(headers, ["sku", "code"])
        name_col = _guess_column(headers, ["name", "product"])
        desc_col = _guess_column(headers, ["desc", "spec"])

        rows = []
        for row in reader:
            if not any(v.strip() for v in row.values() if v):
                continue

            rows.append({
                "sku": row.get(sku_col),
                "name": row.get(name_col),
                "description": row.get(desc_col),
                "raw": row
            })

        if replace_mode:
            products_collection.delete_many({})

        if rows:
            products_collection.insert_many(rows)

        return jsonify({
            "inserted": len(rows),
            "total_products": products_collection.count_documents({})
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/catalog/status", methods=["GET"])
def catalog_status():
    total = products_collection.count_documents({})
    return jsonify({"has_catalog": total > 0, "total_products": total})


# =========================================================
# TECHNICAL MATCH
# =========================================================
@app.route("/technical/match/<rfp_id>", methods=["GET"])
def technical_match(rfp_id):
    try:
        rfp = rfps_collection.find_one({"_id": ObjectId(rfp_id)})
        if not rfp:
            return jsonify({"error": "RFP not found"}), 404

        products = list(products_collection.find())
        matches = match_rfp_with_products(rfp, products)

        return jsonify({"rfp_id": rfp_id, "matches": matches})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =========================================================
# WORKFLOW EXECUTION (SSE)
# =========================================================
@app.route("/workflow/execute", methods=["POST"])
def execute_workflow():
    data = request.get_json()
    url = data.get("url")

    if not url:
        return jsonify({"error": "URL required"}), 400

    if products_collection.count_documents({}) == 0:
        return jsonify({"error": "Upload catalogue first"}), 400

    def stream():
        try:
            for update in execute_rfp_workflow(url, catalogue_uploaded=True):
                for node, payload in update.items():
                    stage_map = {
                        "sales_agent": "sales",
                        "technical_agent": "technical",
                        "pricing_agent": "pricing",
                        "master_agent": "master",
                        "__end__": "complete"
                    }
                    yield f"data: {json.dumps({'stage': stage_map.get(node), 'data': payload})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'stage': 'error', 'error': str(e)})}\n\n"

    return Response(stream(), mimetype="text/event-stream")


# =========================================================
# PDF / WORD HELPERS
# =========================================================
def generate_pdf(report):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer)
    styles = getSampleStyleSheet()

    content = [
        Paragraph("<b>ProposeIQ – RFP Report</b>", styles["Title"]),
        Paragraph(json.dumps(report, indent=2), styles["Normal"])
    ]

    doc.build(content)
    buffer.seek(0)
    return buffer


def generate_word(report):
    doc = Document()
    doc.add_heading("ProposeIQ – RFP Report", level=1)
    doc.add_paragraph(json.dumps(report, indent=2))

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


# =========================================================
# DOWNLOAD ROUTES
# =========================================================
@app.route("/download/pdf", methods=["POST"])
def download_pdf():
    pdf = generate_pdf(request.json)
    return send_file(pdf, as_attachment=True,
                     download_name="proposal.pdf",
                     mimetype="application/pdf")


@app.route("/download/word", methods=["POST"])
def download_word():
    word = generate_word(request.json)
    return send_file(word, as_attachment=True,
                     download_name="report.docx",
                     mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


# =========================================================
# MAIN
# =========================================================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
