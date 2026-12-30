# Database Rental Service - MVP

เว็บไซต์ต้นแบบสำหรับแนวคิด "Database Rental Service"

Flow:
User -> Website -> Backend/API -> Approval -> Docker Database -> Connection String -> User

## Run
ต้องมี Docker Desktop / Docker Engine + Docker Compose

```bash
docker compose up --build
```

เปิด http://localhost:8080

Backend: http://localhost:5000

MVP นี้จำลองขั้นตอน Request -> Approve -> Connection String ก่อน
ขั้นต่อไปสามารถเชื่อม Docker API เพื่อสร้าง Container แยกต่อผู้ใช้จริงได้
