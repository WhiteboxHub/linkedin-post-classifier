#!/bin/bash
# Pull an Ollama model

MODEL=${1:-mistral:7b}

echo "Pulling Ollama model: $MODEL"
docker exec -it image_llm_service ollama pull $MODEL

echo "Model $MODEL pulled successfully!"

