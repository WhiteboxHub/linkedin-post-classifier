# Quick Start Guide

## 1. Prerequisites
- Docker and Docker Compose installed
- 8GB+ RAM recommended
- Images in the `./all_data` directory
- Supported file types: `.jpg`, `.jpeg`, `.png`, `.gif`

## 2. Initial Setup (First Time Only)

### Step 1: Start Database Services
```bash
docker-compose up -d postgres neo4j
```

Wait about 10-15 seconds for services to initialize and be healthy. You can check status with:
```bash
docker-compose ps
```

### Step 2: Pull Ollama Model

First, start the Ollama service:
```bash
docker-compose up -d ollama
```

Wait 30-60 seconds for Ollama to start. You can verify it's running with:
```bash
docker-compose ps ollama
# OR
docker ps | findstr image_llm_service
```

Once the container is running, pull a model:
```bash
docker exec -it image_llm_service ollama pull mistral:7b
```

**Note:** If you get "No such container" error, make sure you've run `docker-compose up -d ollama` first and waited for it to start.

Alternative models you can use:
- `llama2:7b` - Llama 2 7B
- `phi3:mini` - Phi-3 Mini (smaller, faster)
- `mistral:7b` - Mistral 7B (recommended)

### Step 3: Initialize Image Data

Make sure your images are in the `./all_data` directory, then run:

**Linux/Mac:**
```bash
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

**Notes:**
- Docker uses forward slashes (`/`) in volume paths even on Windows
- The backend container will be built automatically if it doesn't exist (may take a few minutes the first time)

This will:
- Scan all images in `./all_data` directory (supports .jpg, .jpeg, .png, .gif)
- Create metadata records in PostgreSQL
- Initialize processing status

### Step 4: Start All Services
```bash
docker-compose up -d
```

This will start all remaining services:
- OCR service (Tesseract)
- LLM processor (Ollama integration)
- Backend API (FastAPI)
- Frontend (React)

The OCR and LLM processors will start working automatically in the background.

## 3. Verify Services

### Check Service Status
```bash
docker-compose ps
```

All services should be running.

### View Logs
```bash
# All services
docker-compose logs -f

# Specific services
docker-compose logs -f ocr_service
docker-compose logs -f llm_processor
docker-compose logs -f backend
```

### Access Services
- **React UI**: http://localhost:3000
- **API Documentation**: http://localhost:8000/docs
- **Neo4j Browser**: http://localhost:7474 (login: neo4j/password)

## 4. Processing Flow

Once services are running:

1. **OCR Processing** (`ocr_service`): Automatically processes images in batches of 5
   - Extracts text using Tesseract
   - Stores results in PostgreSQL
   - Updates processing status

2. **LLM Processing** (`llm_processor`): Automatically processes OCR results in batches of 5
   - Categorizes content using Ollama
   - Extracts tags and relationships
   - Stores in PostgreSQL and Neo4j

3. **View Results**: Browse images, categories, and relationships in the React UI

## 5. Monitoring Progress

### Check Processing Statistics
Visit http://localhost:8000/api/stats

Or use curl:
```bash
curl http://localhost:8000/api/stats
```

### Check Database
```bash
# PostgreSQL
docker exec -it image_metadata_db psql -U postgres -d image_metadata
# Then run: SELECT COUNT(*) FROM images;
#          SELECT COUNT(*) FROM ocr_results WHERE ocr_status = 'success';
#          SELECT COUNT(*) FROM llm_results WHERE llm_status = 'success';

# Neo4j
docker exec -it image_graph_db cypher-shell -u neo4j -p password
# Then run: MATCH (n) RETURN count(n);
```

## 6. Common Issues

### Ollama Container Not Found / "No such container"
If you see "Error response from daemon: No such container: image_llm_service":

1. **Start the Ollama service first:**
   ```bash
   docker-compose up -d ollama
   ```

2. **Wait 30-60 seconds for it to start, then verify:**
   ```bash
   docker-compose ps ollama
   # OR (Windows PowerShell/CMD)
   docker ps | findstr image_llm_service
   # OR (Linux/Mac)
   docker ps | grep image_llm_service
   ```

3. **Then pull the model:**
   ```bash
   docker exec -it image_llm_service ollama pull mistral:7b
   ```

### Ollama Model Not Found
Make sure Ollama service is running, then check and pull the model:
```bash
docker-compose ps ollama  # Check if service is running
docker exec -it image_llm_service ollama list  # List available models
docker exec -it image_llm_service ollama pull mistral:7b  # Pull the model
```

Note: Model download can take several minutes depending on your internet connection.

### Services Not Processing
Check logs for errors:
```bash
docker-compose logs ocr_service
docker-compose logs llm_processor
```

### Out of Memory
Reduce batch sizes in `docker-compose.yml`:
- Change `BATCH_SIZE=5` to `BATCH_SIZE=3` for OCR and LLM services
- Reduce Neo4j memory limits if needed

### Reset Everything (WARNING: This deletes all data!)
```bash
docker-compose down -v  # Stops all services and removes volumes (deletes all data)
docker-compose up -d    # Restarts fresh
```

After resetting, you'll need to:
1. Pull the Ollama model again (Step 2)
2. Initialize image data again (Step 3)

## 7. Next Steps

- Browse images by category at http://localhost:3000/categories
- Search for images at http://localhost:3000/images
- View relationship graph at http://localhost:3000/graph
- Explore API at http://localhost:8000/docs

