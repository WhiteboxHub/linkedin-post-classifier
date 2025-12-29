# Image Metadata Processing System

A comprehensive system for processing images through OCR, LLM-based classification, and graph database storage with a React UI.

## Architecture

- **OCR**: Tesseract for text extraction
- **LLM**: Ollama with small models (7B-13B recommended)
- **Graph Database**: Neo4j for relationship storage
- **Metadata Database**: PostgreSQL for structured data
- **Backend**: FastAPI REST API
- **Frontend**: React UI
- **Orchestration**: Docker Compose

## Getting Started

### Prerequisites

- Docker and Dodocker exec -it image_llm_service ollama pull mistral:7b
- Error response from daemon: No such container: image_llm_servicecker Compose
- At least 8GB RAM (recommended 16GB)
- Images in the `./all_data` directory (supported formats: .jpg, .jpeg, .png, .gif)

### Initial Setup

1. **Prepare the image data**:

   ```bash
   # Run the data preparation tool to inventory images and create database records
   docker-compose run --rm -v "$(pwd)/all_data:/app/images" backend python /app/data_prep/prepare_data.py /app/images
   ```

   **Windows (PowerShell):**

   ```powershell
   docker-compose run --rm -v "${PWD}/all_data:/app/images" backend python /app/data_prep/prepare_data.py /app/images
   ```

   **Windows (CMD):**

   ```cmd
   docker-compose run --rm -v "%CD%/all_data:/app/images" backend python /app/data_prep/prepare_data.py /app/images
   ```
2. **Pull the Ollama model** (first time only):

   First, start the Ollama service:

   ```bash
   docker-compose up -d ollama
   ```

   Wait 30-60 seconds for the service to start, then pull a model:

   ```bash
   docker exec -it image_llm_service ollama pull mistral:7b
   ```

   Or use another model:

   ```bash
   docker exec -it image_llm_service ollama pull llama2:7b
   docker exec -it image_llm_service ollama pull phi3:mini
   ```

   **Note:** If you get "No such container" error, ensure you've started the ollama service first with `docker-compose up -d ollama`.
3. **Start all services**:

   ```bash
   docker-compose up -d
   ```
4. **Access the UI**:

   - React UI: http://localhost:3000
   - FastAPI Docs: http://localhost:8000/docs
   - Neo4j Browser: http://localhost:7474 (neo4j/password)

### Services

- **PostgreSQL**: Port 5432 (user: postgres, password: postgres, db: image_metadata)
- **Neo4j**: Ports 7474 (HTTP), 7687 (Bolt)
- **Ollama**: Port 11434
- **FastAPI Backend**: Port 8000
- **React Frontend**: Port 3000
- **OCR Service**: Runs automatically in background
- **LLM Processor**: Runs automatically in background

## Processing Flow

1. **Data Preparation**: Images are inventoried and metadata records created
2. **OCR Processing**: Tesseract extracts text from images (batched, 5 images at a time)
3. **LLM Processing**: Ollama categorizes content and extracts relationships (batched, 5 images at a time)
4. **Graph Sync**: Relationships are stored in Neo4j
5. **UI Exploration**: Browse and visualize through React interface

## Configuration

### Batch Sizes

Edit `docker-compose.yml` to adjust batch sizes:

- `BATCH_SIZE=5` for OCR service
- `BATCH_SIZE=5` for LLM processor

### Memory Limits

- Neo4j: Limited to 2GB heap (configurable in docker-compose.yml)
- Ollama: Limited to 8GB (configurable)

### Model Selection

Set `LLM_MODEL` environment variable in `docker-compose.yml` under `llm_processor` service:

```yaml
environment:
  - LLM_MODEL=mistral:7b  # or llama2:7b, phi3:mini, etc.
```

## API Endpoints

- `GET /api/images` - List images (with filtering)
- `GET /api/images/{id}` - Get image details
- `GET /api/images/{id}/ocr` - Get OCR results
- `GET /api/images/{id}/llm` - Get LLM analysis
- `GET /api/images/{id}/file` - Serve image file
- `GET /api/images/{id}/relationships` - Get graph relationships
- `GET /api/graph` - Get graph visualization data
- `GET /api/categories` - List all categories
- `GET /api/tags` - List all tags
- `GET /api/stats` - Get processing statistics

## Database Schema

### PostgreSQL Tables

- `images` - Image metadata
- `ocr_results` - OCR extraction results
- `llm_results` - LLM classification results
- `processing_status` - Processing state flags
- `categories` - Category lookup
- `tags` - Tag lookup
- `image_relationships` - Image-to-image relationships
- `processing_logs` - Operation logs

### Neo4j Graph Model

- **Nodes**: Post (image_id, file_name, category), Category, Tag
- **Relationships**: BELONGS_TO (Post → Category), HAS_TAG (Post → Tag), RELATED_TO (Post → Post)

## Development

### Running Individual Services

```bash
# Start only databases
docker-compose up -d postgres neo4j

# Start backend
docker-compose up backend

# Start frontend
docker-compose up frontend
```

### Viewing Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f ocr_service
docker-compose logs -f llm_processor
docker-compose logs -f backend
```

### Database Access

```bash
# PostgreSQL
docker exec -it image_metadata_db psql -U postgres -d image_metadata

# Neo4j Cypher Shell
docker exec -it image_graph_db cypher-shell -u neo4j -p password
```

## Testing

Process a small sample (50 images) first:

```sql
-- In PostgreSQL, limit processing to first 50 images
UPDATE processing_status SET ocr_done = FALSE, llm_done = FALSE 
WHERE image_id IN (
  SELECT image_id FROM images ORDER BY created_at LIMIT 50
);
```

## Troubleshooting

### Ollama Model Not Found

```bash
docker exec -it image_llm_service ollama list
docker exec -it image_llm_service ollama pull mistral:7b
```

### Neo4j Memory Issues

Reduce memory limits in `docker-compose.yml`:

```yaml
NEO4J_dbms_memory_heap_max__size: 1G
NEO4J_dbms_memory_pagecache_size: 256m
```

### OCR Service Not Processing

Check logs:

```bash
docker-compose logs ocr_service
```

Ensure images are mounted correctly and accessible.

### LLM Timeouts

Increase timeout in `llm_service/llm_processor.py` or reduce batch size.


















## 📦 Services

### 🗄 PostgreSQL — Metadata Storage

Stores OCR text, image info, and LLM-generated categories/tags.

### 🌐 Neo4j — Graph Database

Stores semantic relationships such as:

* Image → Tag
* Tag → Concept
* Image → Category

### 🤖 LLM Processor + Ollama

Uses **Mistral-8B** to generate:

* Categories
* Descriptive tags
* Semantic labels

### 🔎 OCR Service (Tesseract)

Scans images in `all_data/`, extracts text, and writes to PostgreSQL.



## 🏁 Quickstart

### 1) Add images

Place images into:

```
./all_data/
```

### 2) Start the stack

```
docker compose up --build
```

### 3) Access services

| Service            | URL                                                      |
| ------------------ | -------------------------------------------------------- |
| Frontend (React)   | [http://localhost:3000](http://localhost:3000)           |
| API Docs (FastAPI) | [http://localhost:8000/docs](http://localhost:8000/docs) |
| Neo4j Browser      | [http://localhost:7474](http://localhost:7474)           |
| PostgreSQL         | localhost:5432                                           |
| Ollama API         | [http://localhost:11434](http://localhost:11434)         |

---

## 🗂 Volumes

Persistent data is stored in:

* `postgres_data`
* `neo4j_data`
* `neo4j_logs`
* `ollama_data`
* `ocr_output`

---

## 🧪 Health Monitoring

Check container status:

```
docker compose ps
```

---

## 🧹 Teardown & Cleanup Script

This project includes a helper script to safely shut down the Docker stack and optionally remove:

* Containers
* Built images
* Project-scoped Docker volumes (data)

The script:

1. Brings down the Docker Compose stack
2. Lists all images referenced by the compose file and lets you choose whether to delete one
3. Detects volumes created for this compose project and allows selective deletion

### ▶️ Run the script

```
./cleanup.sh
```

> (Make sure it is executable: `chmod +x cleanup.sh`)

You will be prompted interactively before any image or volume is deleted, so accidental data removal is avoided.

This is useful when:

* Resetting the environment from scratch
* Rebuilding services cleanly
* Clearing old test data or persistent state

---

## 💡 Troubleshooting

If the LLM model is missing inside the Ollama container:

```
ollama pull mistral
```

If a service fails to start, wait for Postgres/Neo4j health checks and restart the dependent containers.

