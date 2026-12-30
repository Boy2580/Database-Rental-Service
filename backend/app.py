from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import uuid

app = Flask(__name__)
CORS(app)

requests_db = []

DATABASES = {
    "postgresql": {"name": "PostgreSQL", "port": 5432, "host": "postgres"},
    "mysql": {"name": "MySQL", "port": 3306, "host": "mysql"}
}

@app.get("/api/databases")
def databases():
    return jsonify(DATABASES)

@app.get("/api/requests")
def get_requests():
    return jsonify(requests_db)

@app.post("/api/requests")
def create_request():
    data = request.get_json() or {}
    db_type = data.get("db_type")
    username = data.get("username", "student")

    if db_type not in DATABASES:
        return jsonify({"error": "Unsupported database type"}), 400

    item = {
        "id": str(uuid.uuid4())[:8],
        "username": username,
        "db_type": db_type,
        "status": "PENDING",
        "connection_string": None,
        "created_at": datetime.now().isoformat(timespec="seconds")
    }
    requests_db.append(item)
    return jsonify(item), 201

@app.post("/api/requests/<request_id>/approve")
def approve(request_id):
    item = next((x for x in requests_db if x["id"] == request_id), None)
    if not item:
        return jsonify({"error": "Request not found"}), 404

    db = DATABASES[item["db_type"]]

    if item["db_type"] == "postgresql":
        item["connection_string"] = f"postgresql://admin:admin123@localhost:{db['port']}/rental_demo"
    else:
        item["connection_string"] = f"mysql://admin:admin123@localhost:{db['port']}/rental_demo"

    item["status"] = "APPROVED"
    return jsonify(item)

@app.get("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
