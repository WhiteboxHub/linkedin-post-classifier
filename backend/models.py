from sqlalchemy import Column, String, Text, Integer, Float, Boolean, TIMESTAMP, ARRAY, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base

class ImageMetadata(Base):
    __tablename__ = "images"
    
    image_id = Column(String(255), primary_key=True)
    source_url = Column(Text)
    file_path = Column(Text, nullable=False)
    file_name = Column(String(255), nullable=False)
    file_size = Column(Integer)
    mime_type = Column(String(100))
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    ocr_result = relationship("OCRResult", back_populates="image", uselist=False)
    llm_result = relationship("LLMResult", back_populates="image", uselist=False)

class OCRResult(Base):
    __tablename__ = "ocr_results"
    
    image_id = Column(String(255), ForeignKey("images.image_id"), primary_key=True)
    raw_text = Column(Text)
    ocr_quality_score = Column(Float)
    ocr_status = Column(String(50), default="pending")
    ocr_error = Column(Text)
    ocr_processed_at = Column(TIMESTAMP)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    image = relationship("ImageMetadata", back_populates="ocr_result")

class LLMResult(Base):
    __tablename__ = "llm_results"
    
    image_id = Column(String(255), ForeignKey("images.image_id"), primary_key=True)
    category = Column(String(255))
    tags = Column(ARRAY(Text))
    relationship_candidates = Column(ARRAY(Text))
    confidence_score = Column(Float)
    llm_status = Column(String(50), default="pending")
    llm_error = Column(Text)
    llm_raw_response = Column(JSON)
    llm_processed_at = Column(TIMESTAMP)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    image = relationship("ImageMetadata", back_populates="llm_result")

class ProcessingStatus(Base):
    __tablename__ = "processing_status"
    
    image_id = Column(String(255), ForeignKey("images.image_id"), primary_key=True)
    ocr_done = Column(Boolean, default=False)
    llm_done = Column(Boolean, default=False)
    graph_synced = Column(Boolean, default=False)
    needs_review = Column(Boolean, default=False)
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

