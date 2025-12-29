import os
import sys
import time
import psycopg2
from psycopg2.extras import execute_values
from PIL import Image
import pytesseract
from pathlib import Path
from typing import List, Tuple
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "5"))
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "image_metadata")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

IMAGES_DIR = "/app/images"

def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        database=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD
    )

def get_pending_images(conn) -> List[Tuple[str, str]]:
    """Get images that need OCR processing"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT i.image_id, i.file_name, i.file_path
        FROM images i
        LEFT JOIN ocr_results ocr ON i.image_id = ocr.image_id
        WHERE ocr.image_id IS NULL OR ocr.ocr_status != 'success'
        ORDER BY i.created_at
        LIMIT %s
    """, (BATCH_SIZE,))
    return cursor.fetchall()

def process_image_ocr(image_path: str) -> Tuple[str, float]:
    """Process a single image with Tesseract OCR
    
    Supports: .jpg, .jpeg, .png, .gif
    For animated GIFs, processes the first frame.
    """
    try:
        # Load and preprocess image
        img = Image.open(image_path)
        
        # Convert to RGB if necessary
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Perform OCR
        text = pytesseract.image_to_string(img)
        
        # Calculate a simple quality score based on text length and character diversity
        # This is a basic heuristic - can be improved
        if len(text.strip()) == 0:
            quality_score = 0.0
        else:
            # Normalize score (0-1) based on text length and diversity
            unique_chars = len(set(text.replace(' ', '').replace('\n', '')))
            quality_score = min(1.0, (len(text) / 1000.0) * 0.5 + (unique_chars / 50.0) * 0.5)
        
        return text.strip(), quality_score
    
    except Exception as e:
        logger.error(f"Error processing image {image_path}: {str(e)}")
        raise

def save_ocr_result(conn, image_id: str, raw_text: str, quality_score: float, status: str, error: str = None):
    """Save OCR result to database"""
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO ocr_results (image_id, raw_text, ocr_quality_score, ocr_status, ocr_error, ocr_processed_at)
        VALUES (%s, %s, %s, %s, %s, NOW())
        ON CONFLICT (image_id) 
        DO UPDATE SET 
            raw_text = EXCLUDED.raw_text,
            ocr_quality_score = EXCLUDED.ocr_quality_score,
            ocr_status = EXCLUDED.ocr_status,
            ocr_error = EXCLUDED.ocr_error,
            ocr_processed_at = NOW(),
            updated_at = NOW()
    """, (image_id, raw_text, quality_score, status, error))
    
    # Update processing status
    cursor.execute("""
        INSERT INTO processing_status (image_id, ocr_done, updated_at)
        VALUES (%s, %s, NOW())
        ON CONFLICT (image_id)
        DO UPDATE SET ocr_done = %s, updated_at = NOW()
    """, (image_id, status == 'success', status == 'success'))
    
    # Log the processing
    cursor.execute("""
        INSERT INTO processing_logs (image_id, process_type, status, message, created_at)
        VALUES (%s, 'ocr', %s, %s, NOW())
    """, (image_id, status, f"OCR processed: {status}"))
    
    conn.commit()

def process_batch():
    """Process a batch of images"""
    conn = get_db_connection()
    try:
        pending_images = get_pending_images(conn)
        
        if not pending_images:
            logger.info("No pending images for OCR processing")
            return False
        
        logger.info(f"Processing {len(pending_images)} images for OCR")
        
        for image_id, file_name, file_path in pending_images:
            full_path = os.path.join(IMAGES_DIR, file_name)
            
            if not os.path.exists(full_path):
                logger.warning(f"Image file not found: {full_path}")
                save_ocr_result(conn, image_id, None, 0.0, "error", f"File not found: {full_path}")
                continue
            
            try:
                logger.info(f"Processing OCR for {image_id}: {file_name}")
                raw_text, quality_score = process_image_ocr(full_path)
                save_ocr_result(conn, image_id, raw_text, quality_score, "success")
                logger.info(f"Successfully processed {image_id}, quality: {quality_score:.2f}")
            except Exception as e:
                logger.error(f"Failed to process {image_id}: {str(e)}")
                save_ocr_result(conn, image_id, None, 0.0, "error", str(e))
        
        return True
    
    finally:
        conn.close()

def main():
    """Main processing loop"""
    logger.info("Starting OCR processor")
    logger.info(f"Batch size: {BATCH_SIZE}, Images directory: {IMAGES_DIR}")
    
    while True:
        try:
            processed = process_batch()
            if not processed:
                # No more images to process, wait before checking again
                logger.info("No images to process, waiting 30 seconds...")
                time.sleep(30)
            else:
                # Wait a bit between batches to throttle processing
                time.sleep(5)
        except KeyboardInterrupt:
            logger.info("Received interrupt signal, shutting down...")
            break
        except Exception as e:
            logger.error(f"Unexpected error in main loop: {str(e)}")
            time.sleep(10)

if __name__ == "__main__":
    main()

