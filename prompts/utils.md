
# utils/def get_embedding_vector_size(config: dict) -> dict

## **Task: Add the Output Vector Size of an Embedding Model** to the config dictionary

Write a Python function that determines the **output vector size** of a given embedding model based on its name and provider and update the input config variable.

The function should take as input a configuration dictionary and return the same dictionary, updated with the computed vector size.

---

### **Configuration Dictionary**

```python
config = {
  "embedding_model": "string",             # Name of the embedding model
  "embedding_model_provider": "string",    # Provider name (e.g., 'openai', 'huggingface', 'sentence-transformers')
  "model_cache_dir": "string",             # Local directory path to cache or load the model
  "vector_size": "int"                     # Output vector size (to be updated by the function)
}
```

---

### **Function Requirements**

* The function must:

  1. Receive the configuration dictionary as input.
  2. Determine the **output vector size** for the specified embedding model.
  3. Update `config["vector_size"]` with the computed size.
  4. Attempt to **load the model from the local cache** located in `config["model_cache_dir"]`.

     * If the model is not found locally, **download it**, use it, and cache it in that directory for future runs.
  5. If an error occurs (e.g., invalid model name or missing dependencies), the function must:

     * **Log the error clearly**
     * **Stop the program execution** immediately.
  6. If successful, return the **updated config dictionary** (not just the vector size).

---

### **Example Usage**

```python
config = {
    "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
    "embedding_model_provider": "huggingface",
    "model_cache_dir": "./models_cache",
    "vector_size": None
}

updated_config = get_embedding_vector_size(config)
print(updated_config)
```

**Expected output:**

```python
{
    "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
    "embedding_model_provider": "huggingface",
    "model_cache_dir": "./models_cache",
    "vector_size": 384
}
```
