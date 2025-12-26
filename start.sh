#!/bin/bash

# Prepare temp directory
export QDRANT__STORAGE__STORAGE_PATH=/tmp/qdrant_storage

echo "Creating Qdrant storage path at $QDRANT__STORAGE__STORAGE_PATH"
mkdir -p "$QDRANT__STORAGE__STORAGE_PATH"

echo "Starting Qdrant in background..."
/qdrant/qdrant &

# Optionally wait for Qdrant to start and insert your documents
# For example, you can poll http://localhost:6333/ready

echo "Starting FastAPI app..."
exec uvicorn endpoint:app --host 0.0.0.0 --port 8080 --workers 1
