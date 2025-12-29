-- Create the image metadata schema
CREATE TABLE IF NOT EXISTS images (
    image_id VARCHAR(255) PRIMARY KEY,
    source_url TEXT,
    file_path TEXT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_size BIGINT,
    mime_type VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- OCR status and results
CREATE TABLE IF NOT EXISTS ocr_results (
    image_id VARCHAR(255) PRIMARY KEY REFERENCES images(image_id),
    raw_text TEXT,
    ocr_quality_score FLOAT,
    ocr_status VARCHAR(50) DEFAULT 'pending',
    ocr_error TEXT,
    ocr_processed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- LLM processing status and results
CREATE TABLE IF NOT EXISTS llm_results (
    image_id VARCHAR(255) PRIMARY KEY REFERENCES images(image_id),
    category VARCHAR(255),
    tags TEXT[], -- Array of tags
    relationship_candidates TEXT[], -- Array of image_ids
    confidence_score FLOAT,
    llm_status VARCHAR(50) DEFAULT 'pending',
    llm_error TEXT,
    llm_raw_response JSONB,
    llm_processed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Processing state flags (denormalized for easier querying)
CREATE TABLE IF NOT EXISTS processing_status (
    image_id VARCHAR(255) PRIMARY KEY REFERENCES images(image_id),
    ocr_done BOOLEAN DEFAULT FALSE,
    llm_done BOOLEAN DEFAULT FALSE,
    graph_synced BOOLEAN DEFAULT FALSE,
    needs_review BOOLEAN DEFAULT FALSE,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Categories lookup table
CREATE TABLE IF NOT EXISTS categories (
    category_id SERIAL PRIMARY KEY,
    category_name VARCHAR(255) UNIQUE NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tags lookup table
CREATE TABLE IF NOT EXISTS tags (
    tag_id SERIAL PRIMARY KEY,
    tag_name VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Image-Category relationships (many-to-many)
CREATE TABLE IF NOT EXISTS image_categories (
    image_id VARCHAR(255) REFERENCES images(image_id),
    category_id INTEGER REFERENCES categories(category_id),
    PRIMARY KEY (image_id, category_id)
);

-- Image-Tag relationships (many-to-many)
CREATE TABLE IF NOT EXISTS image_tags (
    image_id VARCHAR(255) REFERENCES images(image_id),
    tag_id INTEGER REFERENCES tags(tag_id),
    PRIMARY KEY (image_id, tag_id)
);

-- Image-Image relationships
CREATE TABLE IF NOT EXISTS image_relationships (
    source_image_id VARCHAR(255) REFERENCES images(image_id),
    target_image_id VARCHAR(255) REFERENCES images(image_id),
    relationship_type VARCHAR(100) DEFAULT 'related_to',
    confidence FLOAT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_image_id, target_image_id, relationship_type)
);

-- Operational logs
CREATE TABLE IF NOT EXISTS processing_logs (
    log_id SERIAL PRIMARY KEY,
    image_id VARCHAR(255) REFERENCES images(image_id),
    process_type VARCHAR(50), -- 'ocr', 'llm', 'graph_sync'
    status VARCHAR(50), -- 'success', 'error', 'warning'
    message TEXT,
    details JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_ocr_results_status ON ocr_results(ocr_status);
CREATE INDEX IF NOT EXISTS idx_llm_results_status ON llm_results(llm_status);
CREATE INDEX IF NOT EXISTS idx_llm_results_category ON llm_results(category);
CREATE INDEX IF NOT EXISTS idx_processing_status_ocr ON processing_status(ocr_done);
CREATE INDEX IF NOT EXISTS idx_processing_status_llm ON processing_status(llm_done);
CREATE INDEX IF NOT EXISTS idx_processing_status_review ON processing_status(needs_review);
CREATE INDEX IF NOT EXISTS idx_images_file_name ON images(file_name);
CREATE INDEX IF NOT EXISTS idx_processing_logs_image_id ON processing_logs(image_id);
CREATE INDEX IF NOT EXISTS idx_processing_logs_created_at ON processing_logs(created_at);

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers to automatically update updated_at
CREATE TRIGGER update_images_updated_at BEFORE UPDATE ON images
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_ocr_results_updated_at BEFORE UPDATE ON ocr_results
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_llm_results_updated_at BEFORE UPDATE ON llm_results
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

