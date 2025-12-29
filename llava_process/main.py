import os
import time
import json
import psycopg2
from psycopg2.extras import execute_values
from pathlib import Path
from typing import List, Tuple
import logging
import ollama
import tempfile
import shutil

logging.basicConfig(level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ---------------- Config ----------------
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "5"))

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "image_metadata")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
MODEL_NAME = os.getenv("LLM_MODEL", "llava")

IMAGES_DIR = "/app/images"

# ⚠️ Insert your real categories list
CATEGORIES  = [
    "RAG",
    "extend RAG",
    "agentic ai",
    "langgraph agentic ai",
    "mcp agentic ai",
    "rag tool call",
    "agentic tool call",
    "tool call",
    "memory management",
    "cache memory",
    "tool call storage",
    "state management",
    "system architecture",
    "multiagent system",
    "retrieval types",
    "RAG types","ClassicML","Deeplearning",
    "NLP","Gen AI", "Gen AI Library",
    "AI Agents", "AI Agents Library",
    "evaluation","loss functions",
    "calculation",
    "MCP","MCP Library",
    "MCP server",
    "deployment",
    "AWS",
    "GCP","Oracle"
]

SYSTEM_PROMPT = f"""
Analyze the content of this image.

1. Choose ONE main category from this EXACT list:
{", ".join(CATEGORIES)}

2. Generate 3–5 relevant tags (comma-separated keywords).
3. Identify relationships to other images (if none, leave empty).

Respond ONLY with valid JSON in this exact format:

{{
  "category": ["category1"],
  "tags": ["tag1", "tag2", "tag3"],
  "related_image_ids": [],
  "confidence": 0.0
}}
"""

# --------------- Database ----------------

def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        database=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD
    )

def get_pending_images(conn) -> List[Tuple[str,str,str]]:
    """Images not yet processed by LLM"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT i.image_id, i.file_name, i.file_path
        FROM images i
        LEFT JOIN llm_results llm ON i.image_id = llm.image_id
        WHERE llm.image_id IS NULL OR llm.llm_status != 'success'
        ORDER BY i.created_at
        LIMIT %s
    """, (BATCH_SIZE,))
    return cursor.fetchall()

# --------------- LLaVA Call ----------------

def run_llava_on_image(image_path: str) -> dict:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
        shutil.copyfile(image_path, tmp.name)
        temp_path = tmp.name

    res = ollama.chat(
        host=OLLAMA_URL,
        model=MODEL_NAME,
        messages=[{
            "role": "user",
            "content": SYSTEM_PROMPT,
            "images": [temp_path]
        }]
    )

    content = res["message"]["content"]

    try:
        return json.loads(content), None
    except Exception:
        return None, content  # raw text if JSON failed

# --------------- Persistence ----------------

def save_llm_result(conn, image_id, json_data, status, error=None):
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO llm_results (image_id, llm_json, llm_status, llm_error, llm_processed_at)
        VALUES (%s, %s, %s, %s, NOW())
        ON CONFLICT (image_id)
        DO UPDATE SET
            llm_json = EXCLUDED.llm_json,
            llm_status = EXCLUDED.llm_status,
            llm_error = EXCLUDED.llm_error,
            llm_processed_at = NOW(),
            updated_at = NOW()
    """, (image_id, json.dumps(json_data) if json_data else None, status, error))

    cursor.execute("""
        INSERT INTO processing_status (image_id, llm_done, updated_at)
        VALUES (%s, %s, NOW())
        ON CONFLICT (image_id)
        DO UPDATE SET llm_done = %s, updated_at = NOW()
    """, (image_id, status == "success", status == "success"))

    cursor.execute("""
        INSERT INTO processing_logs (image_id, process_type, status, message, created_at)
        VALUES (%s, 'llm', %s, %s, NOW())
    """, (image_id, status, f"LLaVA processed: {status}"))

    conn.commit()

# --------------- Worker Loop ----------------

def process_batch():
    conn = get_db_connection()
    try:
        pending = get_pending_images(conn)
        if not pending:
            logger.info("No pending images for LLM processing")
            return False

        logger.info(f"Processing {len(pending)} images via LLaVA")

        for image_id, file_name, file_path in pending:
            full_path = os.path.join(IMAGES_DIR, file_name)

            if not os.path.exists(full_path):
                logger.warning(f"File not found: {full_path}")
                save_llm_result(conn, image_id, None, "error",
                                f"File not found: {full_path}")
                continue

            logger.info(f"Analyzing image {image_id}: {file_name}")

            result, raw = run_llava_on_image(full_path)

            if result:
                save_llm_result(conn, image_id, result, "success")
                logger.info(f"Success {image_id}")
            else:
                save_llm_result(conn, image_id, None, "error", raw)
                logger.error(f"LLaVA returned non-JSON output for {image_id}")

        return True

    finally:
        conn.close()

def main():
    logger.info("Starting LLM image processor")
    logger.info(f"Batch size={BATCH_SIZE}, Images dir={IMAGES_DIR}")

    while True:
        try:
            processed = process_batch()
            time.sleep(5 if processed else 30)
        except KeyboardInterrupt:
            break
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    main()
