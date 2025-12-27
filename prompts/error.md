



ERROR:    Traceback (most recent call last):
  File "/home/hima/miniconda3/envs/legal-ai2/lib/python3.11/site-packages/starlette/routing.py", line 692, in lifespan
    async with self.lifespan_context(app) as maybe_state:
  File "/home/hima/miniconda3/envs/legal-ai2/lib/python3.11/contextlib.py", line 210, in __aenter__
    return await anext(self.gen)
           ^^^^^^^^^^^^^^^^^^^^^
  File "/home/hima/projets/legal-ai/search-qa/app.py", line 302, in lifespan
    await initialize_application()
  File "/home/hima/projets/legal-ai/search-qa/app.py", line 277, in initialize_application
    qdrant_client, vector_store = initialize_vector_store(documents, embedding_model, RETRIEVAL_MODE )
                                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/hima/projets/legal-ai/search-qa/app.py", line 227, in initialize_vector_store
    vector_store = QdrantVectorStore(**vector_store_kwargs)
                   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/hima/miniconda3/envs/legal-ai2/lib/python3.11/site-packages/langchain_qdrant/qdrant.py", line 210, in __init__
    self._validate_embeddings(retrieval_mode, embedding, sparse_embedding)
  File "/home/hima/miniconda3/envs/legal-ai2/lib/python3.11/site-packages/langchain_qdrant/qdrant.py", line 1175, in _validate_embeddings
    raise ValueError(
ValueError: Both 'embedding' and 'sparse_embedding' cannot be None when retrieval mode is 'hybrid'

ERROR:    Application startup failed. Exiting.
