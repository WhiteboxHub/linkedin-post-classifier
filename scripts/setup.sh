#!/bin/bash
# Complete setup script

set -e

echo "=== Image Metadata Processing System Setup ==="
echo ""

echo "1. Starting Docker services..."
docker-compose up -d postgres neo4j ollama

echo "Waiting for services to be healthy..."
sleep 10

echo "2. Initializing database schema..."
# Schema is automatically initialized via init_db.sql

echo "3. Pulling Ollama model (this may take a while)..."
docker exec image_llm_service ollama pull mistral:7b || echo "Model pull failed, you can pull it later with: docker exec -it image_llm_service ollama pull mistral:7b"

echo "4. Initializing image data..."
docker-compose run --rm -v "$(pwd)/all_data:/app/images" backend python /app/data_prep/prepare_data.py /app/images || echo "Data initialization failed - make sure images are in all_data directory"

echo "5. Starting all services..."
docker-compose up -d

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Services:"
echo "  - React UI: http://localhost:3000"
echo "  - API Docs: http://localhost:8000/docs"
echo "  - Neo4j: http://localhost:7474 (neo4j/password)"
echo ""
echo "To view logs: docker-compose logs -f"
echo "To stop: docker-compose down"

