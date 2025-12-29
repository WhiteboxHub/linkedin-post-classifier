#!/bin/bash
# Initialize data - inventory images and create database records

echo "Initializing image data..."

# docker-compose run --rm -v "$(pwd)/all_data:/app/images" backend python /app/data_prep/prepare_data.py /app/images
docker-compose run --rm -v "$(pwd)/all_data:/app/images" backend python /app/data_prep/prepare_data.py /app/images
echo "Data initialization complete!"

docker-compose up -d

echo "The Docker build is complete!"