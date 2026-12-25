import logging, os, time
from contextlib import asynccontextmanager
import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("api")
REQS = Counter("api_requests_total", "HTTP requests", ["method", "status"])

def db():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "db"), dbname=os.getenv("DB_NAME", "app"),
        user=os.getenv("DB_USER", "app"), password=os.getenv("DB_PASSWORD"),
        connect_timeout=3, row_factory=dict_row)

def init_db():
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS tasks(id SERIAL PRIMARY KEY,"
                  " title TEXT NOT NULL, done BOOLEAN NOT NULL DEFAULT false)")

@asynccontextmanager
async def lifespan(app):
    for _ in range(20):
        try:
            init_db(); break
        except psycopg.Error as e:
            log.warning("db not ready: %s", e); time.sleep(2)
    yield

app = FastAPI(title="Tasks API", lifespan=lifespan)

@app.middleware("http")
async def access_log(request: Request, call_next):
    r = await call_next(request)
    REQS.labels(request.method, r.status_code).inc()
    log.info("%s %s -> %s", request.method, request.url.path, r.status_code)
    return r

@app.exception_handler(psycopg.Error)
async def db_error(request: Request, exc: psycopg.Error):
    log.error("db error: %s", exc)
    return JSONResponse({"detail": "database unavailable"}, status_code=503)

class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)

class TaskPatch(BaseModel):
    done: bool

def one(sql, args):
    with db() as c:
        row = c.execute(sql, args).fetchone()
    if not row:
        raise HTTPException(404, "task not found")
    return row

@app.get("/")
def root():
    return {"student": os.getenv("STUDENT"), "app": os.getenv("APP"), "version": os.getenv("VERSION")}

@app.get("/health")
def health():
    with db() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/tasks")
def list_tasks():
    with db() as c:
        return c.execute("SELECT * FROM tasks ORDER BY id").fetchall()

@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    return one("SELECT * FROM tasks WHERE id=%s", (task_id,))

@app.post("/tasks", status_code=201)
def create_task(t: TaskIn):
    return one("INSERT INTO tasks(title) VALUES(%s) RETURNING *", (t.title,))

@app.patch("/tasks/{task_id}")
def update_task(task_id: int, t: TaskPatch):
    return one("UPDATE tasks SET done=%s WHERE id=%s RETURNING *", (t.done, task_id))

@app.delete("/tasks/{task_id}")
def delete_task(task_id: int):
    return one("DELETE FROM tasks WHERE id=%s RETURNING *", (task_id,))
