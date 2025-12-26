import os
import json
import hashlib
import shutil
import time
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Literal
from datetime import datetime

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore, RetrievalMode, FastEmbedSparse
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, SparseVectorParams, SparseIndexParams

logger = logging.getLogger(__name__)


class VectorStoreCacheManager:
    """Manages caching and loading of Qdrant vector stores."""
    
    CACHE_METADATA_FILE = "cache_metadata.json"
    QDRANT_STORAGE_DIR = "qdrant_storage"
    
    def __init__(
        self,
        cache_dir: str,
        collection_name: str,
        embedding_model_name: str,
        vector_size: int,
        retrieval_mode: str = "default"
    ):
        """
        Initialize cache manager.
        
        Args:
            cache_dir: Base directory for caching
            collection_name: Name of the Qdrant collection
            embedding_model_name: Name/identifier of the embedding model
            vector_size: Dimension of the embedding vectors
            retrieval_mode: Retrieval mode (default, sparse, hybrid)
        """
        self.cache_dir = Path(cache_dir)
        self.collection_name = collection_name
        self.embedding_model_name = embedding_model_name
        self.vector_size = vector_size
        self.retrieval_mode = retrieval_mode
        
        # Create cache directory if it doesn't exist
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Qdrant storage path
        self.qdrant_storage_path = self.cache_dir / self.QDRANT_STORAGE_DIR
        self.metadata_path = self.cache_dir / self.CACHE_METADATA_FILE
    
    def _compute_cache_hash(self, documents: List[Document]) -> str:
        """
        Compute a hash of the documents to detect changes.
        
        Args:
            documents: List of documents
            
        Returns:
            SHA256 hash string
        """
        # Create a deterministic representation of documents
        doc_content = []
        for doc in sorted(documents, key=lambda d: d.page_content):
            content_str = f"{doc.page_content}|{json.dumps(doc.metadata, sort_keys=True)}"
            doc_content.append(content_str)
        
        combined = "\n".join(doc_content)
        return hashlib.sha256(combined.encode()).hexdigest()
    
    def _create_metadata(self, documents: List[Document], num_vectors: int) -> Dict:
        """
        Create metadata for the cache.
        
        Args:
            documents: List of documents
            num_vectors: Number of vectors in the collection
            
        Returns:
            Metadata dictionary
        """
        return {
            "version": "1.0",
            "timestamp": datetime.utcnow().isoformat(),
            "collection_name": self.collection_name,
            "embedding_model": self.embedding_model_name,
            "vector_size": self.vector_size,
            "retrieval_mode": self.retrieval_mode,
            "num_documents": len(documents),
            "num_vectors": num_vectors,
            "documents_hash": self._compute_cache_hash(documents)
        }
    
    def _save_metadata(self, metadata: Dict):
        """Save metadata to disk atomically."""
        # Write to temporary file first
        temp_path = self.metadata_path.with_suffix('.tmp')
        with open(temp_path, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        # Atomic rename (works on both Unix and Windows)
        temp_path.replace(self.metadata_path)
        logger.info(f"Metadata saved to {self.metadata_path}")
    
    def _load_metadata(self) -> Optional[Dict]:
        """Load metadata from disk."""
        try:
            if not self.metadata_path.exists():
                return None
            
            with open(self.metadata_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load metadata: {e}")
            return None
    
    def _validate_cache(self, metadata: Dict, documents: List[Document]) -> bool:
        """
        Validate if the cached vector store is compatible with current configuration.
        
        Args:
            metadata: Cached metadata
            documents: Current documents
            
        Returns:
            True if cache is valid, False otherwise
        """
        # Check collection name
        if metadata.get("collection_name") != self.collection_name:
            logger.warning(f"Collection name mismatch: {metadata.get('collection_name')} != {self.collection_name}")
            return False
        
        # Check embedding model
        if metadata.get("embedding_model") != self.embedding_model_name:
            logger.warning(f"Embedding model mismatch: {metadata.get('embedding_model')} != {self.embedding_model_name}")
            return False
        
        # Check vector size
        if metadata.get("vector_size") != self.vector_size:
            logger.warning(f"Vector size mismatch: {metadata.get('vector_size')} != {self.vector_size}")
            return False
        
        # Check retrieval mode
        if metadata.get("retrieval_mode") != self.retrieval_mode:
            logger.warning(f"Retrieval mode mismatch: {metadata.get('retrieval_mode')} != {self.retrieval_mode}")
            return False
        
        # Check documents hash
        current_hash = self._compute_cache_hash(documents)
        if metadata.get("documents_hash") != current_hash:
            logger.warning("Documents have changed since cache was created")
            return False
        
        # Check if storage directory exists
        if not self.qdrant_storage_path.exists():
            logger.warning(f"Storage directory not found: {self.qdrant_storage_path}")
            return False
        
        logger.info("Cache validation passed")
        return True
    
    def cache_exists(self) -> bool:
        """Check if a cache exists."""
        return self.metadata_path.exists() and self.qdrant_storage_path.exists()
    
    def load_from_cache(
        self,
        documents: List[Document],
        embedding_model: HuggingFaceEmbeddings,
        sparse_embedding_model: Optional[FastEmbedSparse] = None,
        sparse_vector_name: str = "sparse-text"
    ) -> Optional[Tuple[QdrantClient, QdrantVectorStore]]:
        """
        Load vector store from cache if valid.
        
        Args:
            documents: Current documents (for validation)
            embedding_model: Embedding model instance
            sparse_embedding_model: Sparse embedding model (optional)
            sparse_vector_name: Name for sparse vectors
            
        Returns:
            Tuple of (QdrantClient, QdrantVectorStore) if cache is valid, None otherwise
        """
        logger.info("Attempting to load vector store from cache...")
        
        if not self.cache_exists():
            logger.info("No cache found")
            return None
        
        # Load and validate metadata
        metadata = self._load_metadata()
        if not metadata:
            logger.warning("Failed to load metadata")
            return None
        
        if not self._validate_cache(metadata, documents):
            logger.warning("Cache validation failed")
            return None
        
        try:
            # Initialize Qdrant client with persistent storage
            client = QdrantClient(path=str(self.qdrant_storage_path))
            
            # Verify collection exists
            collections = client.get_collections().collections
            if not any(c.name == self.collection_name for c in collections):
                logger.warning(f"Collection '{self.collection_name}' not found in cache")
                return None
            
            # Get collection info
            collection_info = client.get_collection(self.collection_name)
            logger.info(f"Loaded collection with {collection_info.points_count} points")
            
            # Prepare vector store configuration
            vector_store_kwargs = {
                "client": client,
                "collection_name": self.collection_name,
            }
            
            # Configure based on retrieval mode
            if self.retrieval_mode == "sparse":
                if sparse_embedding_model is None:
                    sparse_embedding_model = FastEmbedSparse(model_name="Qdrant/bm25")
                vector_store_kwargs["sparse_embedding"] = sparse_embedding_model
                vector_store_kwargs["retrieval_mode"] = RetrievalMode.SPARSE
                vector_store_kwargs["sparse_vector_name"] = sparse_vector_name
                
            elif self.retrieval_mode == "hybrid":
                if sparse_embedding_model is None:
                    sparse_embedding_model = FastEmbedSparse(model_name="Qdrant/bm25")
                vector_store_kwargs["embedding"] = embedding_model
                vector_store_kwargs["sparse_embedding"] = sparse_embedding_model
                vector_store_kwargs["retrieval_mode"] = RetrievalMode.HYBRID
                vector_store_kwargs["sparse_vector_name"] = sparse_vector_name
                
            else:  # default mode
                vector_store_kwargs["embedding"] = embedding_model
            
            vector_store = QdrantVectorStore(**vector_store_kwargs)
            
            logger.info(f"Successfully loaded vector store from cache (created: {metadata.get('timestamp')})")
            return client, vector_store
            
        except Exception as e:
            logger.error(f"Failed to load from cache: {e}")
            return None
    
    def save_to_cache(
        self,
        client: QdrantClient,
        documents: List[Document]
    ):
        """
        Save vector store to cache.
        
        Args:
            client: Qdrant client with data to cache
            documents: Documents that were indexed
        """
        logger.info("Saving vector store to cache...")
        start_time = time.time()
        
        try:
            # Get collection info
            collection_info = client.get_collection(self.collection_name)
            num_vectors = collection_info.points_count
            
            # For in-memory client, we need to create a snapshot and restore it
            # to a persistent storage location
            
            # Create temporary snapshot
            snapshot_info = client.create_snapshot(collection_name=self.collection_name)
            logger.info(f"Created snapshot: {snapshot_info.name}")
            
            # Create persistent client
            self.qdrant_storage_path.mkdir(parents=True, exist_ok=True)
            persistent_client = QdrantClient(path=str(self.qdrant_storage_path))
            
            # Check if collection already exists in persistent storage
            collections = persistent_client.get_collections().collections
            if any(c.name == self.collection_name for c in collections):
                logger.info(f"Deleting existing collection '{self.collection_name}' from cache")
                persistent_client.delete_collection(self.collection_name)
            
            # Recover snapshot to persistent storage
            # Download snapshot from in-memory client
            snapshot_path = self.cache_dir / snapshot_info.name
            with open(snapshot_path, 'wb') as f:
                for chunk in client.download_snapshot(
                    collection_name=self.collection_name,
                    snapshot_name=snapshot_info.name
                ):
                    f.write(chunk)
            
            logger.info(f"Downloaded snapshot to {snapshot_path}")
            
            # Restore snapshot to persistent storage
            with open(snapshot_path, 'rb') as f:
                persistent_client.recover_snapshot(
                    collection_name=self.collection_name,
                    snapshot=f.read()
                )
            
            logger.info("Snapshot restored to persistent storage")
            
            # Clean up temporary snapshot file
            snapshot_path.unlink()
            client.delete_snapshot(
                collection_name=self.collection_name,
                snapshot_name=snapshot_info.name
            )
            
            # Create and save metadata
            metadata = self._create_metadata(documents, num_vectors)
            self._save_metadata(metadata)
            
            save_time = time.time() - start_time
            logger.info(f"Vector store cached successfully in {save_time:.2f}s")
            
        except Exception as e:
            logger.error(f"Failed to save cache: {e}")
            # Clean up partial cache on failure
            if self.qdrant_storage_path.exists():
                shutil.rmtree(self.qdrant_storage_path, ignore_errors=True)
            if self.metadata_path.exists():
                self.metadata_path.unlink()
            raise
    
    def clear_cache(self):
        """Clear the cache directory."""
        logger.info("Clearing cache...")
        if self.qdrant_storage_path.exists():
            shutil.rmtree(self.qdrant_storage_path)
        if self.metadata_path.exists():
            self.metadata_path.unlink()
        logger.info("Cache cleared")


def initialize_vector_store_with_cache(
    documents: List[Document],
    embedding_model: HuggingFaceEmbeddings,
    embedding_model_name: str,
    collection_name: str,
    vector_size: int,
    cache_dir: str,
    retrieval_mode: Literal["default", "sparse", "hybrid"] = "default",
    sparse_embedding_model: Optional[FastEmbedSparse] = None,
    sparse_vector_name: str = "sparse-text",
    force_rebuild: bool = False
) -> Tuple[QdrantClient, QdrantVectorStore]:
    """
    Initialize vector store with caching support.
    
    Args:
        documents: List of documents to index
        embedding_model: HuggingFace embedding model
        embedding_model_name: Name/identifier of embedding model (for cache validation)
        collection_name: Qdrant collection name
        vector_size: Dimension of embedding vectors
        cache_dir: Directory for caching
        retrieval_mode: Retrieval strategy (default, sparse, hybrid)
        sparse_embedding_model: Sparse embedding model (optional)
        sparse_vector_name: Name for sparse vectors
        force_rebuild: If True, ignore cache and rebuild from scratch
        
    Returns:
        Tuple of (QdrantClient, QdrantVectorStore)
    """
    cache_manager = VectorStoreCacheManager(
        cache_dir=cache_dir,
        collection_name=collection_name,
        embedding_model_name=embedding_model_name,
        vector_size=vector_size,
        retrieval_mode=retrieval_mode
    )
    
    # Try to load from cache
    if not force_rebuild:
        cached_result = cache_manager.load_from_cache(
            documents=documents,
            embedding_model=embedding_model,
            sparse_embedding_model=sparse_embedding_model,
            sparse_vector_name=sparse_vector_name
        )
        
        if cached_result is not None:
            return cached_result
    
    # Cache not available or force rebuild - create new vector store
    logger.info("Building vector store from scratch...")
    client, vector_store = _create_vector_store(
        documents=documents,
        embedding_model=embedding_model,
        collection_name=collection_name,
        vector_size=vector_size,
        retrieval_mode=retrieval_mode,
        sparse_embedding_model=sparse_embedding_model,
        sparse_vector_name=sparse_vector_name
    )
    
    # Save to cache
    try:
        cache_manager.save_to_cache(client, documents)
    except Exception as e:
        logger.warning(f"Failed to save cache (continuing anyway): {e}")
    
    return client, vector_store


def _create_vector_store(
    documents: List[Document],
    embedding_model: HuggingFaceEmbeddings,
    collection_name: str,
    vector_size: int,
    retrieval_mode: Literal["default", "sparse", "hybrid"] = "default",
    sparse_embedding_model: Optional[FastEmbedSparse] = None,
    sparse_vector_name: str = "sparse-text"
) -> Tuple[QdrantClient, QdrantVectorStore]:
    """
    Create a new vector store (original implementation).
    
    This is the original initialize_vector_store function with minimal changes.
    """
    logger.info(f"Creating vector store with retrieval mode: {retrieval_mode}")
    start_time = time.time()
    
    try:
        # Initialize Qdrant client in memory mode
        client = QdrantClient(":memory:")
        
        # Configure collection based on retrieval mode
        if retrieval_mode in ["sparse", "hybrid"]:
            logger.info(f"Creating collection with sparse vector support (name: {sparse_vector_name})")
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=Distance.COSINE
                ),
                sparse_vectors_config={
                    sparse_vector_name: SparseVectorParams(
                        index=SparseIndexParams(on_disk=False)
                    )
                }
            )
        else:
            logger.info("Creating collection with dense vectors only")
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=Distance.COSINE
                )
            )
        
        # Prepare vector store configuration
        vector_store_kwargs = {
            "client": client,
            "collection_name": collection_name,
        }
        
        # Configure based on retrieval mode
        if retrieval_mode == "sparse":
            if sparse_embedding_model is None:
                sparse_embedding_model = FastEmbedSparse(model_name="Qdrant/bm25")
                logger.info("Auto-initialized FastEmbedSparse with BM25 model")
            
            vector_store_kwargs["sparse_embedding"] = sparse_embedding_model
            vector_store_kwargs["retrieval_mode"] = RetrievalMode.SPARSE
            vector_store_kwargs["sparse_vector_name"] = sparse_vector_name
            logger.info("Using SPARSE retrieval mode (keyword-based search)")
            
        elif retrieval_mode == "hybrid":
            if sparse_embedding_model is None:
                sparse_embedding_model = FastEmbedSparse(model_name="Qdrant/bm25")
                logger.info("Auto-initialized FastEmbedSparse with BM25 model")
            
            vector_store_kwargs["embedding"] = embedding_model
            vector_store_kwargs["sparse_embedding"] = sparse_embedding_model
            vector_store_kwargs["retrieval_mode"] = RetrievalMode.HYBRID
            vector_store_kwargs["sparse_vector_name"] = sparse_vector_name
            logger.info("Using HYBRID retrieval mode (dense + sparse)")
            
        else:  # default mode
            vector_store_kwargs["embedding"] = embedding_model
            logger.info("Using DEFAULT retrieval mode (dense vector search)")
        
        vector_store = QdrantVectorStore(**vector_store_kwargs)
        
        # Add documents in batches
        batch_size = 100
        total_docs = len(documents)
        
        for i in range(0, total_docs, batch_size):
            batch = documents[i:i + batch_size]
            vector_store.add_documents(batch)
            logger.info(f"Indexed batch {i//batch_size + 1}/{(total_docs-1)//batch_size + 1}")
        
        init_time = time.time() - start_time
        logger.info(f"Vector store created with {total_docs} documents in {init_time:.2f}s")
        
        return client, vector_store
        
    except Exception as e:
        logger.error(f"Failed to create vector store: {e}")
        raise