import os
import json
import hashlib
import shutil
import time
import logging
from datetime import datetime
from typing import Tuple, Optional, Literal, List
from qdrant_client import QdrantClient
from qdrant_client.models import CollectionInfo
from langchain_qdrant import QdrantVectorStore
from langchain_core.documents import Document
from utils import ( 
  load_config
  )


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app_config = load_config("domains/legal/config.json")
# Your global settings (from environment)
VECTOR_DB_CACHE_DIR = app_config["model_cache_dir"]
COLLECTION_NAME = app_config["collection_name"] 

CACHE_METADATA_FILE = "cache_metadata.json"
CACHE_SCHEMA_VERSION = "1.0"

# -----
# import os
# import json
# import hashlib
# import shutil
# import time
# from datetime import datetime
# from typing import Tuple, Optional, Literal, List
# from qdrant_client import QdrantClient
# from langchain_qdrant import QdrantVectorStore
# from langchain_core.documents import Document

# # Global configuration (ensure these are set in your environment)
# VECTOR_DB_CACHE_DIR = os.getenv("VECTOR_DB_CACHE_DIR", "./vector_cache")
# COLLECTION_NAME = "your_collection_name"

# CACHE_METADATA_FILE = "cache_metadata.json"
# CACHE_SCHEMA_VERSION = "1.1"


class VectorStoreCacheManager:
    """Manages persistent Qdrant vector store caching on disk."""

    def __init__(self, cache_dir: str, collection_name: str, chunks_file: str = None):
        self.cache_dir = os.path.abspath(cache_dir)
        self.collection_name = collection_name
        self.metadata_path = os.path.join(self.cache_dir, CACHE_METADATA_FILE)
        self.chunks_file = chunks_file
        os.makedirs(self.cache_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def load_or_create(
        self,
        documents: List[Document],
        embedding_model,
        initialize_fn,
        retrieval_mode: Literal["default", "sparse", "hybrid"] = "default",
        create_snapshot: bool = False,
    ) -> Tuple[QdrantClient, QdrantVectorStore]:
        """
        Loads cached Qdrant collection if valid, otherwise rebuilds via initialize_fn().

        Args:
            documents: Documents to embed if cache missing
            embedding_model: Embedding model instance
            initialize_fn: Function that builds a new vector store
            retrieval_mode: Retrieval strategy ("default" | "sparse" | "hybrid")
            create_snapshot: Whether to export snapshot after successful creation
        """
        if self._is_cache_valid(embedding_model):
            print("[Cache] ✅ Valid cached vector store found. Loading from disk...")
            return self._load_from_cache()
        else:
            print("[Cache] ⚙️  No valid cache found. Rebuilding vector store...")
            qdrant_client, vector_store = initialize_fn(
                documents, embedding_model, retrieval_mode
            )

            print("[Cache] 💾 Saving new vector store to disk...")
            self._save_to_cache(qdrant_client, embedding_model)

            if create_snapshot:
                try:
                    self._create_snapshot(qdrant_client)
                except Exception as e:
                    print(f"[Cache] ⚠️ Snapshot creation failed: {e}")

            return qdrant_client, vector_store

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _is_cache_valid(self, embedding_model) -> bool:
        """Check metadata, collection existence, and optional checksum."""
        try:
            if not os.path.exists(self.metadata_path):
                return False

            with open(self.metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)

            if metadata.get("schema_version") != CACHE_SCHEMA_VERSION:
                print("[Cache] Schema version mismatch")
                return False

            if metadata.get("collection_name") != self.collection_name:
                print("[Cache] Collection name mismatch")
                return False

            model_name = getattr(embedding_model, "model_name", None)
            if model_name and metadata.get("embedding_model") != model_name:
                print("[Cache] Embedding model mismatch")
                return False

            expected_collection_dir = os.path.join(self.cache_dir, self.collection_name)
            if not os.path.exists(expected_collection_dir):
                print("[Cache] Collection directory missing")
                return False

            checksum_path = metadata.get("checksum_path")
            if checksum_path and os.path.exists(checksum_path):
                with open(checksum_path, "r") as cf:
                    expected_hash = cf.read().strip()
                actual_hash = self._compute_dir_checksum(expected_collection_dir)
                if expected_hash != actual_hash:
                    print("[Cache] Checksum mismatch")
                    return False

            return True

        except Exception as e:
            print(f"[Cache] Validation error: {e}")
            return False

    def _load_from_cache(self) -> Tuple[QdrantClient, QdrantVectorStore]:
        """Load a persistent Qdrant client and vector store from disk."""
        client = QdrantClient(path=self.cache_dir)
        vector_store = QdrantVectorStore(client=client, collection_name=self.collection_name)
        return client, vector_store

    # def _save_to_cache(self, client: QdrantClient, embedding_model):
    #     """Persist metadata and ensure consistency."""
    #     if getattr(client, "location", None) is None:
    #         logger.info("[Cache] ℹ️ Remote Qdrant detected — skipping embedded path validation.")
    #     else:
    #         logger.info(f"[Cache] Embedded Qdrant path: {client.location}")
    #         time.sleep(1)  # small fsync delay

    #     metadata = {
    #         "schema_version": CACHE_SCHEMA_VERSION,
    #         "collection_name": self.collection_name,
    #         "created_at": datetime.utcnow().isoformat(),
    #         "embedding_model": getattr(embedding_model, "model_name", "unknown"),
    #     }

    #     collection_dir = os.path.join(self.cache_dir, self.collection_name)
    #     checksum = self._compute_dir_checksum(collection_dir)
    #     checksum_path = os.path.join(self.cache_dir, "checksum.txt")

    #     with open(checksum_path, "w") as cf:
    #         cf.write(checksum)

    #     metadata["checksum_path"] = checksum_path

    #     tmp_metadata = self.metadata_path + ".tmp"
    #     with open(tmp_metadata, "w", encoding="utf-8") as f:
    #         json.dump(metadata, f, indent=2)
    #     os.replace(tmp_metadata, self.metadata_path)


    def _save_to_cache(self, client: QdrantClient, embedding_model):
        """Persist metadata and ensure consistency."""
        if getattr(client, "location", None) is None:
            logger.info("[Cache] ℹ️ Remote Qdrant detected — skipping embedded path validation.")
        else:
            logger.info(f"[Cache] Embedded Qdrant path: {client.location}")
            time.sleep(1)  # small fsync delay

        metadata = {
            "schema_version": CACHE_SCHEMA_VERSION,
            "collection_name": self.collection_name,
            "created_at": datetime.utcnow().isoformat(),
            "embedding_model": getattr(embedding_model, "model_name", "unknown"),
        }

        # NEW: Store chunks file metadata
        if self.chunks_file and os.path.exists(self.chunks_file):
            metadata["chunks_file"] = self.chunks_file
            metadata["chunks_mtime"] = os.path.getmtime(self.chunks_file)
            metadata["chunks_size"] = os.path.getsize(self.chunks_file)

        collection_dir = os.path.join(self.cache_dir, self.collection_name)
        checksum = self._compute_dir_checksum(collection_dir)
        checksum_path = os.path.join(self.cache_dir, "checksum.txt")

        with open(checksum_path, "w") as cf:
            cf.write(checksum)

        metadata["checksum_path"] = checksum_path

        tmp_metadata = self.metadata_path + ".tmp"
        with open(tmp_metadata, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)
        os.replace(tmp_metadata, self.metadata_path)
    

    def _create_snapshot(self, client: QdrantClient):
        """Optional: create a Qdrant snapshot for durability."""
        try:
            snapshot = client.create_snapshot(self.collection_name)
            print(f"[Cache] 📦 Snapshot created: {snapshot.name}")
        except Exception as e:
            print(f"[Cache] ⚠️ Snapshot creation failed: {e}")

    @staticmethod
    def _compute_dir_checksum(directory: str) -> str:
        """Compute combined SHA256 checksum for all files in directory."""
        hash_obj = hashlib.sha256()
        for root, _, files in os.walk(directory):
            for name in sorted(files):
                path = os.path.join(root, name)
                with open(path, "rb") as f:
                    while chunk := f.read(8192):
                        hash_obj.update(chunk)
        return hash_obj.hexdigest()


    def _is_cache_valid(self, embedding_model) -> bool:
        """Check metadata, collection existence, and optional checksum."""
        try:
            if not os.path.exists(self.metadata_path):
                return False

            with open(self.metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)

            if metadata.get("schema_version") != CACHE_SCHEMA_VERSION:
                print("[Cache] Schema version mismatch")
                return False

            if metadata.get("collection_name") != self.collection_name:
                print("[Cache] Collection name mismatch")
                return False

            model_name = getattr(embedding_model, "model_name", None)
            if model_name and metadata.get("embedding_model") != model_name:
                print("[Cache] Embedding model mismatch")
                return False

            # NEW: Check if chunks file has changed
            if self.chunks_file and os.path.exists(self.chunks_file):
                current_mtime = os.path.getmtime(self.chunks_file)
                current_size = os.path.getsize(self.chunks_file)
                
                if (metadata.get("chunks_mtime") != current_mtime or 
                    metadata.get("chunks_size") != current_size):
                    print(f"[Cache] Chunks file changed (mtime or size mismatch)")
                    return False

            expected_collection_dir = os.path.join(self.cache_dir, self.collection_name)
            if not os.path.exists(expected_collection_dir):
                print("[Cache] Collection directory missing")
                return False

            checksum_path = metadata.get("checksum_path")
            if checksum_path and os.path.exists(checksum_path):
                with open(checksum_path, "r") as cf:
                    expected_hash = cf.read().strip()
                actual_hash = self._compute_dir_checksum(expected_collection_dir)
                if expected_hash != actual_hash:
                    print("[Cache] Checksum mismatch")
                    return False

            return True

        except Exception as e:
            print(f"[Cache] Validation error: {e}")
            return False
