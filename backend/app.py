from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import uuid
import secrets
import string
import os
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import pymysql

app = Flask(__name__)
CORS(app)

requests_db = []

# Public IP ของ Cloud Server ที่จะแจกให้ผู้ใช้ภายนอกเชื่อมต่อ
PUBLIC_HOST = os.getenv("PUBLIC_HOST", "185.84.160.169")

DATABASES = {
    "postgresql": {
        "name": "PostgreSQL",
        "host": "postgres",           # ชื่อ service ใน docker-compose.yml (สำหรับคุยกันภายใน)
        "internal_port": 5432,
        "external_port": 5432,        # พอร์ตที่เปิดให้คนนอกต่อจาก docker-compose.yml
        "admin_user": os.getenv("PG_ADMIN_USER", "admin"),
        "admin_pass": os.getenv("PG_ADMIN_PASS", "admin123"),
        "admin_db": os.getenv("PG_ADMIN_DB", "rental_demo"),
    },
    "mysql": {
        "name": "MySQL",
        "host": "mysql",              # ชื่อ service ใน docker-compose.yml (สำหรับคุยกันภายใน)
        "internal_port": 3306,
        "external_port": 3307,        # พอร์ตที่เปิดให้คนนอกต่อจาก docker-compose.yml
        "admin_user": os.getenv("MYSQL_ADMIN_USER", "root"),
        "admin_pass": os.getenv("MYSQL_ADMIN_PASS", "admin123"),
    },
}

def generate_password(length=12):
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))

def provision_postgres(db_name, db_user, db_pass, cfg):
    conn = psycopg2.connect(
        host=cfg["host"],
        port=cfg["internal_port"],
        user=cfg["admin_user"],
        password=cfg["admin_pass"],
        dbname=cfg["admin_db"],
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE {db_name};")
            cur.execute(f"CREATE USER {db_user} WITH PASSWORD %s;", (db_pass,))
            cur.execute(f"GRANT ALL PRIVILEGES ON DATABASE {db_name} TO {db_user};")
    finally:
        conn.close()

    # ให้สิทธิ์บน schema public (จำเป็นสำหรับ PostgreSQL 15+)
    db_conn = psycopg2.connect(
        host=cfg["host"],
        port=cfg["internal_port"],
        user=cfg["admin_user"],
        password=cfg["admin_pass"],
        dbname=db_name,
    )
    db_conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    try:
        with db_conn.cursor() as cur:
            cur.execute(f"GRANT ALL ON SCHEMA public TO {db_user};")
    finally:
        db_conn.close()

def provision_mysql(db_name, db_user, db_pass, cfg):
    conn = pymysql.connect(
        host=cfg["host"],
        port=cfg["internal_port"],
        user=cfg["admin_user"],
        password=cfg["admin_pass"],
        autocommit=True,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE `{db_name}`;")
            cur.execute(f"CREATE USER %s@'%%' IDENTIFIED BY %s;", (db_user, db_pass))
            cur.execute(f"GRANT ALL PRIVILEGES ON `{db_name}`.* TO %s@'%%';", (db_user,))
            cur.execute("FLUSH PRIVILEGES;")
    finally:
        conn.close()

@app.get("/api/databases")
def databases():
    return jsonify({
        k: {"name": v["name"], "port": v["external_port"], "host": PUBLIC_HOST}
        for k, v in DATABASES.items()
    })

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
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    requests_db.append(item)
    return jsonify(item), 201

@app.post("/api/requests/<request_id>/approve")
def approve(request_id):
    item = next((x for x in requests_db if x["id"] == request_id), None)
    if not item:
        return jsonify({"error": "Request not found"}), 404

    if item["status"] == "APPROVED" and item["connection_string"]:
        return jsonify(item)

    db_type = item["db_type"]
    cfg = DATABASES[db_type]

    db_name = f"db_{item['id']}"
    db_user = f"user_{item['id']}"
    db_pass = generate_password(12)

    try:
        if db_type == "postgresql":
            provision_postgres(db_name, db_user, db_pass, cfg)
            item["connection_string"] = (
                f"postgresql://{db_user}:{db_pass}@{PUBLIC_HOST}:{cfg['external_port']}/{db_name}"
            )
        else:
            provision_mysql(db_name, db_user, db_pass, cfg)
            item["connection_string"] = (
                f"mysql://{db_user}:{db_pass}@{PUBLIC_HOST}:{cfg['external_port']}/{db_name}"
            )
    except Exception as e:
        return jsonify({"error": f"Failed to provision database: {str(e)}"}), 500

    item["status"] = "APPROVED"
    return jsonify(item)

@app.get("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)