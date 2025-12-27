How about 

------
Suppose I have the following RAG snippet code: a FastApi endpoint and a LangGraph code that contains a `genarate` function `def generate(state: State) -> Dict`. Sometimes I want to customize the document chunks before sending them to the LLM. I also want to do some post-processing from the LLM response before sending the result to the API client. Cuurently all is done in the methode `def generate(state: State) -> Dict` that means I should change the RAG code when I change a domain or I want to preprocess the retrieved document from the vector store before sending them to the LLM,  and postprocess the LLM response.

```python

@app.post("/query")
async def rag_query(payload: RAGQuery):
    """Process RAG query."""
    if not app_state["initialized"]:
        raise HTTPException(
            status_code=503,
            detail="Application not initialized"
        )
    
    if app_state["initialization_error"]:
        raise HTTPException(
            status_code=503,
            detail=app_state["initialization_error"]
        )
    
    try:
        logger.info(f"Processing query: {payload.query[:100]}...")
        start_time = time.time()
        
        # Initialize chat model
        try:
            init_kwargs = {
                "model": payload.model,
                "model_provider": payload.provider
            }
            
            if payload.provider == "ollama":
                init_kwargs["base_url"] = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            
            chat_model = init_chat_model(**init_kwargs)
        except Exception as e:
            logger.error(f"Failed to initialize chat model: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to initialize chat model: {str(e)}"
            )
        
        # Create and run RAG graph
        graph = create_rag_graph(app_state["vector_store"], chat_model)
       
        result = graph.invoke({
            "query": payload.query,
            "top_k": payload.top_k
        })
     
        processing_time = time.time() - start_time
        logger.info(f"Query processed in {processing_time:.2f}s")       
      
        clean_text, references = extract_references(result["content"])
        print(f"\nreferences: {references}\n")
        print(f"\nresult['content']: {result['content']}\n")
        print(f"\nCHUNK_DB original: {CHUNK_DB}\n")
        final_references = generate_llm_references(references, CHUNK_DB)
        print(f"\nfinal_references: {final_references}\n")
        answer = clean_text + "\n\n" +  final_references
        html = markdown.markdown(answer)
        return {
            "response":   html,
            "processing_time": processing_time,
            "documents_retrieved": len(result.get("context", []))
        }
        
    except Exception as e:
        logger.error(f"Query processing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Query processing failed: {str(e)}"
        )


def create_rag_graph(vector_store, chat_model):
    """Create the RAG processing graph."""
    
    def retrieve(state: State) -> Dict:
        """Retrieve relevant documents."""
        start_time = time.time()
        try:
            retrieved_docs = vector_store.similarity_search(
                state["query"], 
                k=state.get("top_k", 20)
            )
            
            processing_time = time.time() - start_time
            logger.info(f"Retrieve documents in: {processing_time:.2f}s")             
            save_documents_to_json(retrieved_docs, "debug.json")                       
            return {"context": retrieved_docs}
        except Exception as e:
            logger.error(f"Retrieval failed: {e}")
            return {"context": []}
    
    def generate(state: State) -> Dict:
        """Generate response from context."""
        start_time = time.time()
        try:
            if not state.get("context"):
                return {"content": "I couldn't find relevant information to answer your question."}
            
            # Format context
            # docs_content = "\n\n".join(
            #     f"[Document {i+1}]: {doc.page_content}"
            #     for i, doc in enumerate(state["context"])
            # )
            

            docs_content = "\n\n".join(
                #f"# {app_config['llm_chunk_name']} {i+1}: \n{doc.page_content}"
                f"# {app_config['llm_chunk_name']} {doc.metadata['chunk_id']}: \n{doc.page_content}"
                for i, doc in enumerate(state["context"])
            )        
                        
            # Create prompt
            prompt_input = USER_PROMPT.format(
                query=state["query"], 
                context=docs_content
            ) if USER_PROMPT else f"Query: {state['query']}\n\nContext: {docs_content}"
            
            # Generate response
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT if SYSTEM_PROMPT else "You are a helpful assistant."},
                {"role": "user", "content": prompt_input}
            ]
            
            response = chat_model.invoke(messages)
            processing_time = time.time() - start_time
            logger.info(f"Response generation in: {processing_time:.2f}s")            
            return {"content": response.content}
            
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            return {"content": "I encountered an error while generating the response."}
    
    # Build graph
    graph = StateGraph(State)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "generate")
    
    return graph.compile()
```
Is there a better to customize the retrieved documents before sending them to the LLM and postprocess the LLM response?


------------

This my code. The class VectorStoreCacheManager is used to manage the cache. How to delete the current cache and rebuild the index when the file chunks.json changes?


```configuration
{
  "chunck_file": "domains/legal/data/chunks.json",
  "embedding_model": "intfloat/multilingual-e5-large",
  "embedding_model_provider": "huggingface",
  "collection_name": "documents",
  "vector_size": 1024,
  "model_cache_dir": "/app/model_cache",
  "vectore_db_cache_dir": "/app/vectore_db_cache",
  "user_prompt_file": "domains/legal/prompts/legal_user_prompt.md",
  "system_prompt_file": "domains/legal/prompts/legal_system_prompt.md",
  "llm_chunk_name": "Source",
  "retrieval_mode": "hybrid"
}
```

```python

CHUNCK_FILE = app_config["chunck_file"]
EMBEDDING_MODEL = app_config["embedding_model"]
COLLECTION_NAME = app_config["collection_name"] 
VECTOR_SIZE = app_config["vector_size"]  # all-MiniLM-L6-v2 dimension
MODEL_CACHE_DIR = app_config["model_cache_dir"]
RETRIEVAL_MODE = app_config["retrieval_mode"]
VECTOR_DB_CACHE_DIR = app_config["vectore_db_cache_dir"]
CHUNK_DB = build_chunk_index(CHUNCK_FILE) 

async def initialize_application():
    logger.info("Starting application initialization...")
    start_time = time.time()

    try:
        documents = load_documents_from_json(CHUNCK_FILE)
        embedding_model = initialize_embedding_model()

        cache_manager = VectorStoreCacheManager(VECTOR_DB_CACHE_DIR, COLLECTION_NAME)
        qdrant_client, vector_store = cache_manager.load_or_create(
            documents=documents,
            embedding_model=embedding_model,
            initialize_fn=initialize_vector_store,
            retrieval_mode=RETRIEVAL_MODE,
        )

        app_state.update({
            "initialized": True,
            "embedding_model": embedding_model,
            "vector_store": vector_store,
            "qdrant_client": qdrant_client,
            "document_count": len(documents),
            "initialization_error": None
        })

        # Initiliaze the CHUNK_DB for LLM response post processing
        #CHUNK_DB = build_chunk_index(CHUNCK_FILE)       

        total_time = time.time() - start_time
        logger.info(f"Application initialized successfully in {total_time:.2f}s")

    except Exception as e:
        error_msg = f"Application initialization failed: {e}"
        logger.error(error_msg)
        app_state["initialization_error"] = error_msg


def initialize_vector_store(
    documents: List[Document],
    embedding_model: HuggingFaceEmbeddings,
    retrieval_mode: Literal["default", "sparse", "hybrid"] = "default",
    sparse_embedding_model: Optional[FastEmbedSparse] = None,
    sparse_vector_name: str = "sparse-text"
) -> Tuple[QdrantClient, QdrantVectorStore]:
    logger.info(f"Initializing vector store with retrieval mode: {retrieval_mode}")
    start_time = time.time()

    try:
        # Initialize Qdrant client
        if os.getenv("QDRANT_URL"):
            client = QdrantClient(url=os.getenv("QDRANT_URL"))  # Remote Qdrant
            logger.info(f"Connected to remote Qdrant at {os.getenv('QDRANT_URL')}")
        else:
            client = QdrantClient(path=VECTOR_DB_CACHE_DIR)  # Embedded mode
            logger.info(f"Using embedded Qdrant at {VECTOR_DB_CACHE_DIR}")

        # Check if collection already exists
        existing_collections = [col.name for col in client.get_collections().collections]
        if COLLECTION_NAME in existing_collections:
            logger.info(f"Collection '{COLLECTION_NAME}' already exists. Skipping creation.")
        else:
            logger.info(f"Creating collection '{COLLECTION_NAME}'...")
            if retrieval_mode in ["sparse", "hybrid"]:
                client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(
                        size=VECTOR_SIZE,
                        distance=Distance.COSINE
                    ),
                    sparse_vectors_config={
                        sparse_vector_name: SparseVectorParams(
                            index=SparseIndexParams(on_disk=False)
                        )
                    }
                )
            else:
                client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(
                        size=VECTOR_SIZE,
                        distance=Distance.COSINE
                    )
                )

        # Prepare vector store configuration
        vector_store_kwargs = {"client": client, "collection_name": COLLECTION_NAME}

        if retrieval_mode == "sparse":
            if sparse_embedding_model is None:
                sparse_embedding_model = FastEmbedSparse(model_name="Qdrant/bm25")
            vector_store_kwargs.update({
                "sparse_embedding": sparse_embedding_model,
                "retrieval_mode": RetrievalMode.SPARSE,
                "sparse_vector_name": sparse_vector_name,
            })
        elif retrieval_mode == "hybrid":
            if sparse_embedding_model is None:
                sparse_embedding_model = FastEmbedSparse(model_name="Qdrant/bm25")
            vector_store_kwargs.update({
                "embedding": embedding_model,
                "sparse_embedding": sparse_embedding_model,
                "retrieval_mode": RetrievalMode.HYBRID,
                "sparse_vector_name": sparse_vector_name,
            })
        else:
            vector_store_kwargs["embedding"] = embedding_model

        vector_store = QdrantVectorStore(**vector_store_kwargs)

        # Add documents only if collection is empty
        collection_info = client.get_collection(COLLECTION_NAME)
        total_docs = len(documents)
        if collection_info.points_count == 0:
            logger.info("Collection is empty, adding documents...")
            batch_size = 100
            for i in range(0, len(documents), batch_size):
                batch = documents[i:i + batch_size]
                vector_store.add_documents(batch)
                #logger.info(f"Indexed batch {i//batch_size + 1}")
                logger.info(f"Indexed batch {i//batch_size + 1}/{(total_docs-1)//batch_size + 1}")

        init_time = time.time() - start_time
        logger.info(f"Vector store ready with {len(documents)} documents in {init_time:.2f}s")
        return client, vector_store

    except Exception as e:
        logger.error(f"Failed to initialize vector store: {e}")
        raise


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



class VectorStoreCacheManager:
    """Manages persistent Qdrant vector store caching on disk."""

    def __init__(self, cache_dir: str, collection_name: str):
        self.cache_dir = os.path.abspath(cache_dir)
        self.collection_name = collection_name
        self.metadata_path = os.path.join(self.cache_dir, CACHE_METADATA_FILE)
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

```





---------

I have a RAG system that use an index that is cached in the local machine. The applications has this config:

```configuration
{
  "chunck_file": "domains/legal/data/chunks.json",
  "embedding_model": "intfloat/multilingual-e5-large",
  "embedding_model_provider": "huggingface",
  "collection_name": "documents",
  "vector_size": 1024,
  "model_cache_dir": "/app/model_cache",
  "vectore_db_cache_dir": "/app/vectore_db_cache",
  "user_prompt_file": "domains/legal/prompts/legal_user_prompt.md",
  "system_prompt_file": "domains/legal/prompts/legal_system_prompt.md",
  "llm_chunk_name": "Source",
  "retrieval_mode": "hybrid"
}
```

the cache folder is the value of `vectore_db_cache_dir`. Curently to have a new index I delete manually the folder config["vectore_db_cache_dir"]. The application then will recreate the new index at startup with the input files.

What is the best way to manage this cache? 


------

System prompt

Act as an expert in building RAG application in python. This is my requirements.txt
```requirements.txt
langchain>=1.0.0,<2.0.0
langchain-core>=1.0.0,<2.0.0
langchain-community>=0.2.0,<0.4.0
langchain-qdrant>=0.1.0,<1.2.0
langgraph>=0.2.0,<1.7.0
langchain-openai==1.0.1
```
I will ask questions. Do not write a program yet.

------

Which of the following content creation do you recommend in 2026?
1. Use WordPress to create blog about topic with high traffic volume
2. Use Nuxt.js to create calculators with high traffic volume

Explain why? I have both WordPress and Nuxt.js skills