import json
import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Dict, List, Optional, Tuple, Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from langchain.chat_models import init_chat_model
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore, RetrievalMode, FastEmbedSparse
from langgraph.graph import START, StateGraph
from pydantic import BaseModel
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, SparseVectorParams, SparseIndexParams

from qdrant_locale_cache import VectorStoreCacheManager

import markdown

from domain_logic import domain_logic

from utils import ( 
  load_config,
  load_prompt_from_file,
  save_documents_to_json,
  get_embedding_vector_size,
  load_json_list,
  extract_references,
  build_chunk_index,
  generate_llm_references
  )

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app_config = load_config("config/config.json")
app_config = get_embedding_vector_size(app_config)




CHUNCK_FILE = app_config["chunck_file"]
print(f"\n\nCHUNCK_FILE: {CHUNCK_FILE}\n\n")
EMBEDDING_MODEL = app_config["embedding_model"]
COLLECTION_NAME = app_config["collection_name"] 
VECTOR_SIZE = app_config["vector_size"]  # all-MiniLM-L6-v2 dimension
MODEL_CACHE_DIR = app_config["model_cache_dir"]
RETRIEVAL_MODE = app_config["retrieval_mode"]
VECTOR_DB_CACHE_DIR = app_config["vectore_db_cache_dir"]
MARKDOWN_CONVERSION = app_config["markdown_conversion"]
domain_logic_config = app_config["domain"]
CHUNK_DB = build_chunk_index(CHUNCK_FILE)
# Global state
app_state = {
    "initialized": False,
    "embedding_model": None,
    "vector_store": None,
    "qdrant_client": None,
    "document_count": 0,
    "initialization_error": None
}


def load_documents_from_json(file_path: str) -> List[Document]:
    """Load documents from JSON file and convert to LangChain Documents."""
    logger.info(f"Loading documents from {file_path}")
    start_time = time.time()
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        documents = []
        for item in data:
            if isinstance(item, dict) and 'page_content' in item:
                doc = Document(
                    page_content=item['page_content'],
                    metadata=item.get('metadata', {})
                )
                documents.append(doc)
        
        load_time = time.time() - start_time
        logger.info(f"Loaded {len(documents)} documents in {load_time:.2f}s")
        return documents
        
    except FileNotFoundError:
        logger.error(f"Document file not found: {file_path}")
        raise
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in document file: {e}")
        raise
    except Exception as e:
        logger.error(f"Error loading documents: {e}")
        raise

def initialize_embedding_model() -> HuggingFaceEmbeddings:
    """Initialize and return the embedding model."""
    logger.info("Initializing embedding model...")
    start_time = time.time()
    
    try:
        model = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            cache_folder=MODEL_CACHE_DIR,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        # Warm up the model with a test embedding
        test_embedding = model.embed_query("test")
        if len(test_embedding) != VECTOR_SIZE:
            raise ValueError(f"Expected embedding size {VECTOR_SIZE}, got {len(test_embedding)}")
        
        init_time = time.time() - start_time
        logger.info(f"Embedding model initialized in {init_time:.2f}s")
        return model
        
    except Exception as e:
        logger.error(f"Failed to initialize embedding model: {e}")
        raise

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

async def initialize_application():
    logger.info("Starting application initialization...")
    start_time = time.time()

    try:
        documents = load_documents_from_json(CHUNCK_FILE)
        embedding_model = initialize_embedding_model()

        cache_manager = VectorStoreCacheManager(VECTOR_DB_CACHE_DIR, COLLECTION_NAME, chunks_file=CHUNCK_FILE)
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
        raise



@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    try:
        await initialize_application()
        yield
    except Exception as e:
        logger.error(f"Startup failed: {e}")
        raise
    finally:
        logger.info("Application shutdown")

# Create FastAPI app with lifespan
app = FastAPI(
    title="Optimized RAG API",
    description="Cost-effective RAG API with in-memory Qdrant",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",     # React dev server
        "http://localhost:8080",     # Your frontend
        "http://127.0.0.1:8080",
        "http://127.0.0.1:5000"                # For local HTML files
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Load prompts at module level
USER_PROMPT = load_prompt_from_file(app_config["user_prompt_file"])
SYSTEM_PROMPT = load_prompt_from_file(app_config["system_prompt_file"])

# Pydantic models
class RAGQuery(BaseModel):
    query: str
    model: str = "gpt-oss:20b"
    provider: str = "ollama"
    top_k: int = 15
    output: Optional[str] = None

class State(Dict):
    query: str
    context: List[Document]
    content: str
    top_k: 20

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
            #save_documents_to_json(retrieved_docs, "debug.json")                       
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
            docs_content = "\n\n".join(
                f"[Document {i+1}]: {doc.page_content}"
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

# API Routes
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    if app_state["initialization_error"]:
        return JSONResponse(
            status_code=503,
            content={
                "status": "error",
                "message": app_state["initialization_error"]
            }
        )
    
    if not app_state["initialized"]:
        return JSONResponse(
            status_code=503,
            content={
                "status": "initializing",
                "message": "Application is still initializing"
            }
        )
    
    return {
        "status": "healthy",
        "document_count": app_state["document_count"],
        "embedding_model": EMBEDDING_MODEL
    }

@app.get("/ready")
async def readiness_check():
    """Readiness check endpoint."""
    if app_state["initialized"] and not app_state["initialization_error"]:
        return {"status": "ready"}
    
    return JSONResponse(
        status_code=503,
        content={"status": "not ready"}
    )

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

        print(f"type result: {type(result)}") 


        #print(f"\n\nresult: {result}\n\n")  
        
        response_text = result["content"]
        print(f"result content: {type(response_text)}")
        if MARKDOWN_CONVERSION:
            response_text = markdown.markdown(response_text)

        #--------------------------------------------------   
        # Post processing LLM response
        #--------------------------------------------------
        if domain_logic_config and domain_logic_config["has_response_processing"]:
            response_text = domain_logic[domain_logic_config["name"]]["response_processing"](response_text, payload)

        #---------end of Post processing LLM response------   
        return {
            "response":   response_text,
            "processing_time": processing_time,
            "documents_retrieved": len(result.get("context", []))
        }
        
    except Exception as e:
        logger.error(f"Query processing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Query processing failed: {str(e)}"
        )

@app.get("/stats")
async def get_stats():
    """Get application statistics."""
    if not app_state["initialized"]:
        raise HTTPException(status_code=503, detail="Application not initialized")
    
    try:
        collection_info = app_state["qdrant_client"].get_collection(COLLECTION_NAME)
        return {
            "status": "initialized",
            "document_count": app_state["document_count"],
            "embedding_model": EMBEDDING_MODEL,
            "collection_info": {
                "name": COLLECTION_NAME,
                "vectors_count": collection_info.vectors_count,
                "status": collection_info.status
            }
        }
    except Exception as e:
        logger.error(f"Stats retrieval failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080,
        log_level="info"
    )