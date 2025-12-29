import os
import sys
import time
import json
import psycopg2
from psycopg2.extras import Json
import httpx
from neo4j import GraphDatabase
from typing import List, Dict, Optional
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "5"))
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "image_metadata")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://neo4j:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

# Use a smaller model as specified
LLM_MODEL = os.getenv("LLM_MODEL", "mistral:7b")

# Valid categories for image classification
VALID_CATEGORIES = [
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

VALID_TAGS = [
    "RAG",
    "Extend-RAG",
    "RAG-Pipeline",
    "RAG-Evaluation",
    "Retrieval-Augmented-Generation",
    "Retrieval-Types",
    "RAG-Types",
    "RAG-Tool-Call",
    "Agentic-AI",
    "Agent-Orchestration",
    "Multi-Agent-System",
    "LangGraph-Agentic-AI",
    "MCP-Agentic-AI",
    "AI-Agents",
    "AI-Agents-Library",
    "Agentic-Tool-Call",
    "Tool-Call",
    "Tool-Call-Storage",
    "Memory-Management",
    "Cache-Memory",
    "State-Management",
    "System-Architecture",
    "Knowledge-Graph-Retrieval",
    "Vector-Database",
    "Document-Chunking",
    "Prompt-Engineering",
    "Context-Window-Management",
    "Long-Term-Memory",
    "Workflow-Automation",
    "Task-Planning-Agents",
    "Classic-ML",
    "Deep-Learning",
    "NLP",
    "Generative-AI",
    "Gen-AI-Library",
    "Model-Evaluation",
    "Loss-Functions",
    "Model-Optimization",
    "Calculation-Pipelines",
    "Inference-Pipelines",
    "MCP",
    "MCP-Library",
    "MCP-Server",
    "API-Integration",
    "Deployment",
    "Cloud-Deployment",
    "AWS",
    "GCP",
    "Oracle-Cloud",
    "Serverless-AI",
    "Containerized-AI",
    "CI/CD-for-AI",
    "Data-Pipelines",
    "Monitoring-and-Logging",
    "Production-RAG",
    "Hybrid-Retrieval",
    "Embedding-Models",
    "Model-Serving",
    "Knowledge-Base-Integration"
]

def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        database=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD
    )

def get_neo4j_driver():
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

def ensure_model_loaded(model: str):
    """Ensure the Ollama model is loaded"""
    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.post(f"{OLLAMA_URL}/api/generate", json={
                "model": model,
                "prompt": "test",
                "stream": False
            })
            if response.status_code == 200:
                logger.info(f"Model {model} is available")
            else:
                logger.warning(f"Model {model} may not be loaded")
    except Exception as e:
        logger.warning(f"Could not verify model {model}: {str(e)}")

def get_pending_images_for_llm(conn) -> List[tuple]:
    """Get images that have OCR but need LLM processing"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT i.image_id, i.file_name, ocr.raw_text
        FROM images i
        INNER JOIN ocr_results ocr ON i.image_id = ocr.image_id
        LEFT JOIN llm_results llm ON i.image_id = llm.image_id
        WHERE ocr.ocr_status = 'success'
          AND (llm.image_id IS NULL OR llm.llm_status != 'success')
          AND ocr.raw_text IS NOT NULL
          AND LENGTH(ocr.raw_text) > 0
        ORDER BY i.created_at
        LIMIT %s
    """, (BATCH_SIZE,))
    return cursor.fetchall()

def create_llm_prompt(ocr_text: str) -> str:
    """Create prompt for LLM to extract categories, tags, and relationships"""
    
    categories_str = ", ".join([f'"{cat}"' for cat in VALID_CATEGORIES])
    tags_str = ','.join(f"{t}" for t in VALID_TAGS)
    prompt = f"""Analyze the following text extracted from an image and extract:
1. A main category from this EXACT list (choose the most appropriate one): {categories_str}
2. A Relevant tags from this EXACT list (choose the most appropriate one):{tags_str} 
3. Potential relationships to other similar images (if any, provide image IDs if mentioned, otherwise leave empty)

Text: "{ocr_text[:1000]}"

IMPORTANT: The category MUST be exactly one from the list above. Do not create new categories.

Respond ONLY with a JSON object in this exact format:
{{
    "category": ["category1", "category2", "category3"](must be from the list above),
    "tags": ["tag1", "tag2", "tag3"],
    "related_image_ids": [],
    "confidence": 0.0-1.0
}}

Do not include any other text, only the JSON object."""
    return prompt

def call_ollama(prompt: str, model: str) -> str:
    """Call Ollama API to get LLM response"""
    try:
        with httpx.Client(timeout=120.0) as client:
            response = client.post(f"{OLLAMA_URL}/api/generate", json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9
                }
            })
            response.raise_for_status()
            result = response.json()
            logger.info(f"Ollama response: {result}")
            return result.get("response", "")
    except Exception as e:
        logger.error(f"Error calling Ollama: {str(e)}")
        raise




def parse_llm_response(response_text: str) -> Dict:
    """Parse LLM response into structured data"""
    try:
        # Try to extract JSON from response
        response_text = response_text.strip()
        
        # Remove markdown code blocks if present
        if response_text.startswith("```"):
            lines = response_text.split("\n")
            response_text = "\n".join(lines[1:-1])
        
        # Find JSON object
        start = response_text.find("{")
        end = response_text.rfind("}") + 1
        if start >= 0 and end > start:
            json_str = response_text[start:end]
            data = json.loads(json_str)
            
            category = data.get("category", ["RAG"])  # Default to RAG
            logger.info(f"Category: {category} this is by aka")
            # Validate category matches one of the defined categories (case-insensitive)
            category_normalized = category
            matched_category = []
            for cat in category:
                for valid_cat in VALID_CATEGORIES:
                    if cat.lower() == valid_cat.lower():
                        matched_category.append(valid_cat)  # Use the exact valid category name
                        break
                
            
            # If no match found, default to first category
            if not matched_category:
                logger.warning(f"Category '{category}' not in valid list, defaulting to 'RAG'")
                matched_category = ["RAG"]
            
            return {
                "category": matched_category,
                "tags": data.get("tags", []),
                "related_image_ids": data.get("related_image_ids", []),
                "confidence": float(data.get("confidence", 0.5))
            }
        else:
            raise ValueError("No JSON object found in response")
    except Exception as e:
        logger.warning(f"Failed to parse LLM response: {str(e)}, response: {response_text[:200]}")
        return {
            "category": "RAG",  # Default to RAG instead of Uncategorized
            "tags": [],
            "related_image_ids": [],
            "confidence": 0.0
        }

def save_llm_result(conn, image_id: str, category: List[str], tags: List[str], 
                   related_ids: List[str], confidence: float, 
                   raw_response: str, status: str, error: str = None):
    """Save LLM result to database"""
    cursor = conn.cursor()

    for cat in category:
    # Insert/update LLM result
        cursor.execute("""
            INSERT INTO llm_results (
                image_id, category, tags, relationship_candidates, 
                confidence_score, llm_status, llm_error, llm_raw_response, llm_processed_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
            ON CONFLICT (image_id)
            DO UPDATE SET
                category = EXCLUDED.category,
                tags = EXCLUDED.tags,
                relationship_candidates = EXCLUDED.relationship_candidates,
                confidence_score = EXCLUDED.confidence_score,
                llm_status = EXCLUDED.llm_status,
                llm_error = EXCLUDED.llm_error,
                llm_raw_response = EXCLUDED.llm_raw_response,
                llm_processed_at = NOW(),
                updated_at = NOW()
        """, (image_id, cat, tags, related_ids, confidence, status, error, Json(json.loads(raw_response) if raw_response and raw_response.strip().startswith('{') else {})))
        
    # Update processing status
    cursor.execute("""
        INSERT INTO processing_status (image_id, llm_done, needs_review, updated_at)
        VALUES (%s, %s, %s, NOW())
        ON CONFLICT (image_id)
        DO UPDATE SET 
            llm_done = %s, 
            needs_review = %s,
            updated_at = NOW()
    """, (image_id, status == 'success', confidence < 0.5, status == 'success', confidence < 0.5))
    
    # Log the processing
    cursor.execute("""
        INSERT INTO processing_logs (image_id, process_type, status, message, details, created_at)
        VALUES (%s, 'llm', %s, %s, %s, NOW())
    """, (image_id, status, f"LLM processed: {status}, confidence: {confidence}", Json({"confidence": confidence, "category": category})))
    
    conn.commit()

def sync_to_neo4j(driver, image_id: str, file_name: str, category: List[str], tags: List[str], related_ids: List[str]):
    """Sync image data to Neo4j graph database"""
    try:
        with driver.session() as session:
            # Create or update Post node
            for cat in category:
                session.run("""
                    MERGE (p:Post {image_id: $image_id})
                    SET p.file_name = $file_name,
                        p.category = $category
                """, image_id=image_id, file_name=file_name, category=cat)
                
            # Create Category node and relationship
            for cat in category:
                if cat:
                    session.run("""
                        MERGE (c:Category {name: $category})
                        MERGE (p:Post {image_id: $image_id})
                        MERGE (p)-[:BELONGS_TO]->(c)
                    """, category=cat, image_id=image_id)
            
            # Create Tag nodes and relationships
            for tag in tags:
                session.run("""
                    MERGE (t:Tag {name: $tag})
                    MERGE (p:Post {image_id: $image_id})
                    MERGE (p)-[:HAS_TAG]->(t)
                """, tag=tag, image_id=image_id)
            
            # Create Post-to-Post relationships
            for related_id in related_ids:
                session.run("""
                    MATCH (p1:Post {image_id: $source_id})
                    MATCH (p2:Post {image_id: $target_id})
                    MERGE (p1)-[:RELATED_TO]->(p2)
                """, source_id=image_id, target_id=related_id)
            
            # Update graph_synced status in Postgres
            conn = get_db_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE processing_status 
                    SET graph_synced = TRUE, updated_at = NOW()
                    WHERE image_id = %s
                """, (image_id,))
                conn.commit()
            finally:
                conn.close()
    
    except Exception as e:
        logger.error(f"Error syncing to Neo4j for {image_id}: {str(e)}")
        raise

def process_batch():
    """Process a batch of images with LLM"""
    conn = get_db_connection()
    driver = get_neo4j_driver()
    
    try:
        pending_images = get_pending_images_for_llm(conn)
        
        if not pending_images:
            logger.info("No pending images for LLM processing")
            return False
        
        logger.info(f"Processing {len(pending_images)} images with LLM")
        
        for image_id, file_name, ocr_text in pending_images:
            try:
                logger.info(f"Processing LLM for {image_id}: {file_name}")
                
                # Create prompt and call LLM
                prompt = create_llm_prompt(ocr_text)
                raw_response = call_ollama(prompt, LLM_MODEL)
                
                # Parse response
                result = parse_llm_response(raw_response)
                
                # Save to Postgres
                save_llm_result(
                    conn, image_id, 
                    result["category"],
                    result["tags"],
                    result["related_image_ids"],
                    result["confidence"],
                    raw_response,
                    "success"
                )
                
                # Sync to Neo4j
                sync_to_neo4j(
                    driver, image_id, file_name,
                    result["category"],
                    result["tags"],
                    result["related_image_ids"]
                )
                
                logger.info(f"Successfully processed {image_id}, category: {result['category']}, confidence: {result['confidence']:.2f}")
                
            except Exception as e:
                logger.error(f"Failed to process {image_id}: {str(e)}")
                save_llm_result(conn, image_id, None, [], [], 0.0, "", "error", str(e))
        
        return True
    
    finally:
        conn.close()
        driver.close()

def main():
    """Main processing loop"""
    logger.info("Starting LLM processor")
    logger.info(f"Batch size: {BATCH_SIZE}, Model: {LLM_MODEL}, Ollama URL: {OLLAMA_URL}")
    
    # Ensure model is loaded
    ensure_model_loaded(LLM_MODEL)
    
    while True:
        try:
            processed = process_batch()
            if not processed:
                logger.info("No images to process, waiting 30 seconds...")
                time.sleep(30)
            else:
                # Wait between batches to throttle processing
                time.sleep(10)
        except KeyboardInterrupt:
            logger.info("Received interrupt signal, shutting down...")
            break
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {str(e)}")
            time.sleep(10)

if __name__ == "__main__":
    main()

# import os
# import time
# import json
# import psycopg2
# import logging
# import httpx
# import tempfile
# import shutil

# from typing import List, Dict, Tuple
# from psycopg2.extras import Json
# from neo4j import GraphDatabase

# # ---------------- LOGGING ---------------- #

# logging.basicConfig(
#     level=logging.INFO,
#     format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
# )
# logger = logging.getLogger("vision-llm-processor")

# # ---------------- CONFIG ---------------- #

# BATCH_SIZE = int(os.getenv("BATCH_SIZE", "5"))

# POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
# POSTGRES_DB = os.getenv("POSTGRES_DB", "image_metadata")
# POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
# POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

# NEO4J_URI = os.getenv("NEO4J_URI", "bolt://neo4j:7687")
# NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
# NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

# OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
# MODEL_NAME = os.getenv("LLM_MODEL", "llava")

# IMAGES_DIR = "/app/images"

# VALID_CATEGORIES = [
#     "RAG","extend RAG","agentic ai","langgraph agentic ai","mcp agentic ai",
#     "rag tool call","agentic tool call","tool call","memory management",
#     "cache memory","tool call storage","state management","system architecture",
#     "multiagent system","retrieval types","RAG types","ClassicML","Deeplearning",
#     "NLP","Gen AI","Gen AI Library","AI Agents","AI Agents Library","evaluation",
#     "loss functions","calculation","MCP","MCP Library","MCP server",
#     "deployment","AWS","GCP","Oracle"
# ]

# VISION_PROMPT = f"""
# Analyze this image and produce structured metadata.

# 1) Select one or more categories ONLY from this exact list:
# {", ".join(VALID_CATEGORIES)}

# 2) Generate 3–5 relevant tags.
# 3) Identify related image ids if visible (else empty).
# 4) Return confidence score 0–1.

# Respond ONLY with JSON:

# {{
#   "category": ["cat1", "cat2"],
#   "tags": ["tag1","tag2","tag3"],
#   "related_image_ids": [],
#   "confidence": 0.0
# }}
# """

# # ---------------- HELPERS ---------------- #

# def db():
#     return psycopg2.connect(
#         host=POSTGRES_HOST,
#         database=POSTGRES_DB,
#         user=POSTGRES_USER,
#         password=POSTGRES_PASSWORD
#     )

# def neo4j_driver():
#     return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

# # ---------------- FETCH PENDING ---------------- #

# def get_pending(conn) -> List[Tuple[str, str]]:
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT i.image_id, i.file_name
#         FROM images i
#         LEFT JOIN llm_results r ON i.image_id = r.image_id
#         WHERE r.image_id IS NULL OR r.llm_status != 'success'
#         ORDER BY i.created_at
#         LIMIT %s
#     """, (BATCH_SIZE,))
#     rows = cur.fetchall()
#     logger.info(f"Fetched {len(rows)} pending images")
#     return rows

# # ---------------- OLLAMA VISION (HTTPX) ---------------- #

# def call_ollama_vision(image_path: str):
#     with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
#         shutil.copy(image_path, tmp.name)

#     with open(tmp.name, "rb") as f:
#         image_bytes = f.read()

#     payload = {
#         "model": MODEL_NAME,
#         "messages": [{
#             "role": "user",
#             "content": VISION_PROMPT,
#             "images": [image_bytes.decode('latin1')]  # encoded raw bytes
#         }],
#         "stream": False
#     }

#     logger.info(f"Calling Ollama vision model={MODEL_NAME} path={image_path}")

#     try:
#         with httpx.Client(timeout=120.0) as client:
#             res = client.post(f"{OLLAMA_URL}/api/generate", json=payload)
#             res.raise_for_status()
#             result = res.json()
        
#         logger.info(f"Ollama response: {result}")

#         output = result.get("message", {}).get("content", "").strip()

#         logger.info(f"Ollama response text length={len(output)}")
#         return output

#     except Exception as e:
#         logger.error(f"Ollama request failed: {e}")
#         raise

# # ---------------- PARSE RESULT ---------------- #

# def parse_result(text: str) -> Dict:
#     logger.info("Parsing model response...")

#     try:
#         start = text.find("{")
#         end = text.rfind("}") + 1
#         data = json.loads(text[start:end])

#         raw_categories = data.get("category", ["RAG"])
#         if not isinstance(raw_categories, list):
#             raw_categories = [raw_categories]

#         matched = []
#         for c in raw_categories:
#             for v in VALID_CATEGORIES:
#                 if c.lower() == v.lower():
#                     matched.append(v)

#         if not matched:
#             logger.warning(f"Category mismatch → defaulting to RAG | got={raw_categories}")
#             matched = ["RAG"]

#         result = {
#             "category": matched,
#             "tags": data.get("tags", []),
#             "related_image_ids": data.get("related_image_ids", []),
#             "confidence": float(data.get("confidence", 0.5))
#         }

#         logger.info(f"Parsed result: {result}")
#         return result

#     except Exception as e:
#         logger.error(f"Failed parsing JSON: {e}")
#         return {
#             "category": ["RAG"],
#             "tags": [],
#             "related_image_ids": [],
#             "confidence": 0.0
#         }

# # ---------------- SAVE TO DB ---------------- #

# def save_result(conn, image_id, result, raw, status, error=None):
#     cur = conn.cursor()

#     logger.info(
#         f"Saving result status={status} image={image_id} "
#         f"category={result['category']} conf={result['confidence']}"
#     )

#     cur.execute("""
#         INSERT INTO llm_results (
#             image_id, category, tags, relationship_candidates,
#             confidence_score, llm_status, llm_error,
#             llm_raw_response, llm_processed_at
#         )
#         VALUES (%s,%s,%s,%s,%s,%s,%s,%s,NOW())
#         ON CONFLICT (image_id)
#         DO UPDATE SET
#           category = EXCLUDED.category,
#           tags = EXCLUDED.tags,
#           relationship_candidates = EXCLUDED.relationship_candidates,
#           confidence_score = EXCLUDED.confidence_score,
#           llm_status = EXCLUDED.llm_status,
#           llm_error = EXCLUDED.llm_error,
#           llm_raw_response = EXCLUDED.llm_raw_response,
#           llm_processed_at = NOW(),
#           updated_at = NOW()
#     """, (
#         image_id,
#         result["category"],
#         result["tags"],
#         result["related_image_ids"],
#         result["confidence"],
#         status,
#         error,
#         Json({"raw": raw})
#     ))

#     cur.execute("""
#         INSERT INTO processing_status (image_id, llm_done, needs_review, updated_at)
#         VALUES (%s,%s,%s,NOW())
#         ON CONFLICT (image_id)
#         DO UPDATE SET
#           llm_done=%s,
#           needs_review=%s,
#           updated_at=NOW()
#     """, (
#         image_id,
#         status == "success",
#         result["confidence"] < 0.5,
#         status == "success",
#         result["confidence"] < 0.5
#     ))

#     conn.commit()

# # ---------------- NEO4J SYNC ---------------- #

# def sync_graph(driver, image_id, file_name, result):
#     logger.info(f"Syncing Neo4j graph image={image_id}")
#     with driver.session() as s:
#         for cat in result["category"]:
#             s.run("""
#                 MERGE (p:Post {image_id:$id})
#                 SET p.file_name=$name, p.category=$cat
#             """, id=image_id, name=file_name, cat=cat)

#             s.run("""
#                 MERGE (c:Category {name:$cat})
#                 MERGE (p:Post {image_id:$id})
#                 MERGE (p)-[:BELONGS_TO]->(c)
#             """, id=image_id, cat=cat)

#         for t in result["tags"]:
#             s.run("""
#                 MERGE (t:Tag {name:$tag})
#                 MERGE (p:Post {image_id:$id})
#                 MERGE (p)-[:HAS_TAG]->(t)
#             """, id=image_id, tag=t)

#         for rid in result["related_image_ids"]:
#             s.run("""
#                 MATCH (a:Post {image_id:$a})
#                 MATCH (b:Post {image_id:$b})
#                 MERGE (a)-[:RELATED_TO]->(b)
#             """, a=image_id, b=rid)

# # ---------------- BATCH PROCESS ---------------- #

# def process_batch():
#     conn = db()
#     driver = neo4j_driver()

#     try:
#         rows = get_pending(conn)
#         if not rows:
#             logger.info("No pending images — sleeping")
#             return False

#         for image_id, file_name in rows:
#             path = os.path.join(IMAGES_DIR, file_name)

#             logger.info(f"Processing image={image_id} file={file_name}")

#             if not os.path.exists(path):
#                 logger.error(f"Missing image file {path}")
#                 save_result(conn, image_id,
#                             {"category":["RAG"],"tags":[],"related_image_ids":[],"confidence":0},
#                             "", "error", f"Missing file {path}")
#                 continue

#             try:
#                 raw = call_ollama_vision(path)
#                 result = parse_result(raw)
#                 save_result(conn, image_id, result, raw, "success")
#                 sync_graph(driver, image_id, file_name, result)

#             except Exception as e:
#                 logger.exception(f"Processing failed image={image_id}")
#                 save_result(conn, image_id,
#                             {"category":["RAG"],"tags":[],"related_image_ids":[],"confidence":0},
#                             "", "error", str(e))

#         return True

#     finally:
#         conn.close()
#         driver.close()

# # ---------------- MAIN LOOP ---------------- #

# def main():
#     logger.info("Starting Vision LLM Processor (HTTPX + Neo4j)")
#     while True:
#         processed = False
#         try:
#             processed = process_batch()
#         except Exception as e:
#             logger.exception(f"Fatal loop error: {e}")

#         time.sleep(10 if processed else 30)


# if __name__ == "__main__":
#     main()
