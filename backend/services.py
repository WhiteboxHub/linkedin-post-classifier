from sqlalchemy.orm import Session
from sqlalchemy import text, or_
from models import ImageMetadata, OCRResult, LLMResult
from typing import List, Optional
from neo4j import Driver

def get_image_by_id(db: Session, image_id: str) -> Optional[ImageMetadata]:
    return db.query(ImageMetadata).filter(ImageMetadata.image_id == image_id).first()

def get_images(db: Session, skip: int = 0, limit: int = 100) -> List[ImageMetadata]:
    return db.query(ImageMetadata).offset(skip).limit(limit).all()

def get_ocr_result(db: Session, image_id: str) -> Optional[OCRResult]:
    return db.query(OCRResult).filter(OCRResult.image_id == image_id).first()

def get_llm_result(db: Session, image_id: str) -> Optional[LLMResult]:
    return db.query(LLMResult).filter(LLMResult.image_id == image_id).first()

def search_images(db: Session, search_term: str, skip: int = 0, limit: int = 100) -> List[ImageMetadata]:
    search_pattern = f"%{search_term}%"
    return db.query(ImageMetadata).join(OCRResult).filter(
        or_(
            ImageMetadata.file_name.ilike(search_pattern),
            OCRResult.raw_text.ilike(search_pattern)
        )
    ).offset(skip).limit(limit).all()

def get_images_by_category(db: Session, category: str, skip: int = 0, limit: int = 100) -> List[ImageMetadata]:
    return db.query(ImageMetadata).join(LLMResult).filter(
        LLMResult.category == category
    ).offset(skip).limit(limit).all()

def get_images_by_tag(db: Session, tag: str, skip: int = 0, limit: int = 100) -> List[ImageMetadata]:
    return db.query(ImageMetadata).join(LLMResult).filter(
        LLMResult.tags.contains([tag])
    ).offset(skip).limit(limit).all()

def get_graph_relationships(driver: Driver, image_id: str) -> List[dict]:
    query = """
    MATCH (p:Post {image_id: $image_id})-[r]-(related:Post)
    RETURN related.image_id as target_id, 
           related.file_name as target_file_name,
           related.category as target_category,
           type(r) as relationship_type
    """
    with driver.session() as session:
        result = session.run(query, image_id=image_id)
        relationships = []
        for record in result:
            relationships.append({
                "source_id": image_id,
                "target_id": record["target_id"],
                "target_file_name": record["target_file_name"],
                "target_category": record["target_category"],
                "relationship_type": record["relationship_type"]
            })
        return relationships

