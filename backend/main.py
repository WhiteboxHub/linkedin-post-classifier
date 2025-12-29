from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
import os

from database import get_db, get_neo4j_driver
from models import ImageMetadata, OCRResult, LLMResult, ProcessingStatus
from services import (
    get_image_by_id,
    get_images,
    get_ocr_result,
    get_llm_result,
    get_graph_relationships,
    search_images,
    get_images_by_category,
    get_images_by_tag
)

app = FastAPI(title="Image Metadata API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000","*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models for responses
class ImageResponse(BaseModel):
    image_id: str
    file_name: str
    file_path: str
    source_url: Optional[str]
    created_at: datetime
    ocr_status: Optional[str]
    llm_status: Optional[str]
    category: Optional[str]
    tags: List[str]
    
    model_config = {"from_attributes": True}

class RelationshipResponse(BaseModel):
    source_id: str
    target_id: str
    relationship_type: str
    target_category: Optional[str]
    target_file_name: Optional[str]

class GraphNodeResponse(BaseModel):
    id: str
    label: str
    type: str
    category: Optional[str]

class GraphEdgeResponse(BaseModel):
    source: str
    target: str
    type: str

class GraphResponse(BaseModel):
    nodes: List[GraphNodeResponse]
    edges: List[GraphEdgeResponse]

@app.get("/")
async def root():
    return {"message": "Image Metadata API", "version": "1.0.0"}

@app.get("/api/images", response_model=List[ImageResponse])
async def list_images(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    category: Optional[str] = None,
    tag: Optional[str] = None,
    search: Optional[str] = None
):
    """List images with optional filtering"""
    db = next(get_db())
    try:
        if search:
            images = search_images(db, search, skip, limit)
        elif category:
            images = get_images_by_category(db, category, skip, limit)
        elif tag:
            images = get_images_by_tag(db, tag, skip, limit)
        else:
            images = get_images(db, skip, limit)
        
        result = []
        for img in images:
            result.append(ImageResponse(
                image_id=img.image_id,
                file_name=img.file_name,
                file_path=img.file_path,
                source_url=img.source_url,
                created_at=img.created_at,
                ocr_status=img.ocr_result.ocr_status if img.ocr_result else None,
                llm_status=img.llm_result.llm_status if img.llm_result else None,
                category=img.llm_result.category if img.llm_result else None,
                tags=img.llm_result.tags if img.llm_result else []
            ))
        return result
    finally:
        db.close()

@app.get("/api/images/{image_id}", response_model=ImageResponse)
async def get_image(image_id: str):
    """Get a specific image by ID"""
    db = next(get_db())
    try:
        img = get_image_by_id(db, image_id)
        if not img:
            raise HTTPException(status_code=404, detail="Image not found")
        
        return ImageResponse(
            image_id=img.image_id,
            file_name=img.file_name,
            file_path=img.file_path,
            source_url=img.source_url,
            created_at=img.created_at,
            ocr_status=img.ocr_result.ocr_status if img.ocr_result else None,
            llm_status=img.llm_result.llm_status if img.llm_result else None,
            category=img.llm_result.category if img.llm_result else None,
            tags=img.llm_result.tags if img.llm_result else []
        )
    finally:
        db.close()

@app.get("/api/images/{image_id}/ocr")
async def get_image_ocr(image_id: str):
    """Get OCR results for an image"""
    db = next(get_db())
    try:
        ocr_result = get_ocr_result(db, image_id)
        if not ocr_result:
            raise HTTPException(status_code=404, detail="OCR result not found")
        print(ocr_result.__dict__)
        return ocr_result.__dict__
    finally:
        db.close()

@app.get("/api/images/{image_id}/llm")
async def get_image_llm(image_id: str):
    """Get LLM analysis results for an image"""
    db = next(get_db())
    try:
        llm_result = get_llm_result(db, image_id)
        if not llm_result:
            raise HTTPException(status_code=404, detail="LLM result not found")
        return llm_result
    finally:
        db.close()

@app.get("/api/images/{image_id}/file")
async def get_image_file(image_id: str):
    """Serve the image file"""
    db = next(get_db())
    try:
        img = get_image_by_id(db, image_id)
        if not img:
            raise HTTPException(status_code=404, detail="Image not found")
        
        # Use file_name directly from database
        file_path = os.path.join("/app/images", img.file_name)
        if not os.path.exists(file_path):
            # Try alternative path structure
            alt_path = os.path.join("/app/images", img.file_path)
            if os.path.exists(alt_path):
                file_path = alt_path
            else:
                raise HTTPException(status_code=404, detail="Image file not found")
        
        return FileResponse(file_path, media_type=img.mime_type or "image/jpeg")
    finally:
        db.close()

@app.get("/api/images/{image_id}/relationships", response_model=List[RelationshipResponse])
async def get_relationships(image_id: str):
    """Get relationships for an image from graph database"""
    driver = get_neo4j_driver()
    try:
        relationships = get_graph_relationships(driver, image_id)
        return relationships
    finally:
        driver.close()


@app.get("/api/graph", response_model=GraphResponse)
async def get_full_graph(
    limit: int = Query(1000, ge=1, le=5000)
):
    """Return posts and their BELONGS_TO / HAS_TAG relationships."""

    driver = get_neo4j_driver()

    query = """
    MATCH (p:Post)
    WITH p LIMIT $limit

    OPTIONAL MATCH (p)-[r:BELONGS_TO]->(c:Category)
    OPTIONAL MATCH (p)-[t:HAS_TAG]->(tag:Tag)

    RETURN p, collect(DISTINCT c) AS categories,
           collect(DISTINCT tag) AS tags,
           collect(DISTINCT r) AS belong_edges,
           collect(DISTINCT t) AS tag_edges
    """

    try:
        with driver.session() as session:
            result = session.run(query, limit=limit)

            nodes: dict[str, GraphNodeResponse] = {}
            edges: list[GraphEdgeResponse] = []

            def add_node(node):
                if not node:
                    return None
                node_id = node.get("image_id") or getattr(node, "element_id", None)
                if node_id not in nodes:
                    nodes[node_id] = GraphNodeResponse(
                        id=node_id,
                        label=node.get("file_name") or node.get("name") or node_id,
                        type=next(iter(node.labels), None),
                        category=node.get("category"),
                    )
                return node_id

            for record in result:
                p = record["p"]
                categories = record["categories"]
                tags = record["tags"]

                p_id = add_node(p)

                # ---- BELONGS_TO edges ----
                for c in categories:
                    c_id = add_node(c)
                    edges.append(
                        GraphEdgeResponse(
                            source=p_id,
                            target=c_id,
                            type="BELONGS_TO",
                        )
                    )

                # ---- HAS_TAG edges ----
                for tag in tags:
                    tag_id = add_node(tag)
                    edges.append(
                        GraphEdgeResponse(
                            source=p_id,
                            target=tag_id,
                            type="HAS_TAG",
                        )
                    )

            return GraphResponse(
                nodes=list(nodes.values()),
                edges=edges,
            )

    finally:
        driver.close()



@app.get("/api/categories")
async def get_categories():
    """Get all categories"""
    db = next(get_db())
    try:
        from sqlalchemy import text
        result = db.execute(text("SELECT DISTINCT category FROM llm_results WHERE category IS NOT NULL ORDER BY category"))
        categories = [row[0] for row in result]
        return {"categories": categories}
    finally:
        db.close()

@app.get("/api/tags")
async def get_tags():
    """Get all tags"""
    db = next(get_db())
    try:
        from sqlalchemy import text
        result = db.execute(text("""
            SELECT DISTINCT unnest(tags) as tag 
            FROM llm_results 
            WHERE tags IS NOT NULL 
            ORDER BY tag
        """))
        tags = [row[0] for row in result]
        return {"tags": tags}
    finally:
        db.close()


from sqlalchemy import text
@app.get("/api/stats")
async def get_stats():
    """Get processing statistics"""

    try:
        db = next(get_db())

        stats = {}

        # Total images
        stats["total_images"] = db.execute(
            text("SELECT COUNT(*) FROM images")
        ).scalar()

        # OCR stats
        stats["ocr_completed"] = db.execute(
            text("SELECT COUNT(*) FROM ocr_results WHERE ocr_status = 'success'")
        ).scalar()

        # LLM stats
        stats["llm_completed"] = db.execute(
            text("SELECT COUNT(*) FROM llm_results WHERE llm_status = 'success'")
        ).scalar()

        # Categories count
        stats["categories_count"] = db.execute(
            text("""
                SELECT COUNT(DISTINCT category)
                FROM llm_results
                WHERE category IS NOT NULL
            """)
        ).scalar()

        # Tags count (proper unnest usage)
        stats["tags_count"] = db.execute(
            text("""
                SELECT COUNT(DISTINCT tag)
                FROM llm_results,
                LATERAL unnest(tags) AS tag
            """)
        ).scalar()

        return stats

    finally:
        db.close()