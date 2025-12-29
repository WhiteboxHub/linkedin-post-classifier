#!/usr/bin/env python3
"""
Data Preparation Tool
Inventories images and creates initial metadata records in Postgres
"""
import os
import sys
import psycopg2
from pathlib import Path
from datetime import datetime
import mimetypes
import logging
import json

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# #region agent log
def debug_log(message, data=None, hypothesis_id=None):
    try:
        log_entry = {
            "timestamp": int(datetime.now().timestamp() * 1000),
            "location": "prepare_data.py",
            "message": message,
            "data": data or {},
            "sessionId": "debug-session",
            "runId": "run1",
            "hypothesisId": hypothesis_id
        }
        # Try Windows path first (if running on host), then Docker relative path
        log_paths = [
            r"c:\Users\AI ML PC Ajmeer\Desktop\New folder\db-test\.cursor\debug.log",
            "/app/.cursor/debug.log",
            ".cursor/debug.log"
        ]
        for log_path in log_paths:
            try:
                os.makedirs(os.path.dirname(log_path), exist_ok=True)
            except (OSError, ValueError):
                pass
            try:
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(log_entry) + "\n")
                break
            except (OSError, IOError):
                continue
    except Exception:
        pass

# Log initial state when module loads
try:
    debug_log("Script initialized", {
        "sys.path_count": len(sys.path),
        "sys.path_sample": sys.path[:3],
        "cwd": os.getcwd(),
        "script_exists": "__file__" in globals()
    }, "A,B,C")
except Exception:
    pass
# #endregion

# Configuration
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_DB = os.getenv("POSTGRES_DB", "image_metadata")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        database=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD
    )

def normalize_filename(filename: str) -> str:
    """Normalize filename to image_id format"""
    # Remove extension and normalize
    base = Path(filename).stem
    # Replace spaces and special chars with underscores
    base = base.replace(' ', '_').replace('-', '_')
    return base.lower()

def extract_image_metadata(image_path: Path, base_dir: Path) -> dict:
    """Extract metadata from an image file"""
    stat = image_path.stat()
    
    # Guess MIME type
    mime_type, _ = mimetypes.guess_type(str(image_path))
    if not mime_type:
        mime_type = "image/unknown"
    
    # Relative path from base directory
    try:
        rel_path = str(image_path.relative_to(base_dir))
    except ValueError:
        rel_path = image_path.name
    
    return {
        "image_id": normalize_filename(image_path.name),
        "file_name": image_path.name,
        "file_path": rel_path,
        "file_size": stat.st_size,
        "mime_type": mime_type,
        "source_url": None,  # Can be updated later
    }

def inventory_images(images_dir: Path) -> list:
    """Inventory all images in the directory
    
    Supported file types: .jpg, .jpeg, .png, .gif
    """
    image_extensions = {'.jpg', '.jpeg', '.png', '.gif'}
    images = []
    
    logger.info(f"Scanning directory: {images_dir}")
    
    for file_path in images_dir.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in image_extensions:
            try:
                metadata = extract_image_metadata(file_path, images_dir)
                images.append(metadata)
                logger.info(f"Found image: {metadata['file_name']} -> {metadata['image_id']}")
            except Exception as e:
                logger.warning(f"Error processing {file_path}: {str(e)}")
    
    logger.info(f"Found {len(images)} images")
    return images

def insert_image_metadata(conn, images: list):
    """Insert image metadata into database"""
    cursor = conn.cursor()
    
    inserted = 0
    updated = 0
    
    for img in images:
        try:
            cursor.execute("""
                INSERT INTO images (image_id, file_name, file_path, file_size, mime_type, source_url, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
                ON CONFLICT (image_id) 
                DO UPDATE SET
                    file_name = EXCLUDED.file_name,
                    file_path = EXCLUDED.file_path,
                    file_size = EXCLUDED.file_size,
                    mime_type = EXCLUDED.mime_type,
                    updated_at = NOW()
                RETURNING (xmax = 0) AS inserted
            """, (img['image_id'], img['file_name'], img['file_path'], 
                  img['file_size'], img['mime_type'], img['source_url']))
            
            result = cursor.fetchone()
            if result and result[0]:
                inserted += 1
            else:
                updated += 1
            
            # Initialize processing status
            cursor.execute("""
                INSERT INTO processing_status (image_id, ocr_done, llm_done, graph_synced, needs_review, updated_at)
                VALUES (%s, FALSE, FALSE, FALSE, FALSE, NOW())
                ON CONFLICT (image_id) DO NOTHING
            """, (img['image_id'],))
        
        except Exception as e:
            logger.error(f"Error inserting {img['image_id']}: {str(e)}")
            conn.rollback()
            continue
    
    conn.commit()
    logger.info(f"Inserted {inserted} new images, updated {updated} existing images")

def main():
    """Main function"""
    # #region agent log
    debug_log("main() entry", {
        "argv": sys.argv,
        "argv_count": len(sys.argv),
        "cwd": os.getcwd(),
        "sys_path_sample": sys.path[:3]
    }, "A,B,C")
    # #endregion
    
    if len(sys.argv) < 2:
        logger.error("Usage: python prepare_data.py <images_directory>")
        sys.exit(1)
    
    images_dir = Path(sys.argv[1])
    
    # #region agent log
    debug_log("images_dir parsed", {
        "images_dir": str(images_dir),
        "exists": images_dir.exists(),
        "is_dir": images_dir.is_dir() if images_dir.exists() else False
    }, "A,B,C")
    # #endregion
    
    if not images_dir.exists() or not images_dir.is_dir():
        logger.error(f"Directory does not exist: {images_dir}")
        sys.exit(1)
    
    logger.info("Starting data preparation")
    
    # #region agent log
    debug_log("Before inventory_images", {"images_dir": str(images_dir)}, "A,B,C")
    # #endregion
    
    # Inventory images
    images = inventory_images(images_dir)
    
    # #region agent log
    debug_log("After inventory_images", {"images_count": len(images)}, "A,B,C")
    # #endregion
    
    if not images:
        logger.warning("No images found in directory")
        return
    
    # Connect to database
    try:
        conn = get_db_connection()
        logger.info("Connected to database")
        
        # Insert metadata
        insert_image_metadata(conn, images)
        
        logger.info("Data preparation completed successfully")
        
    except psycopg2.Error as e:
        logger.error(f"Database error: {str(e)}")
        sys.exit(1)
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    main()

