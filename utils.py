#from langchain.schema import Document
from langchain_core.documents import Document
import json
from typing import List, Dict, Optional, Any, Tuple
from pathlib import Path
import logging
import re
from jinja2 import Template



# Configure logging (you can customize this as needed)
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")



# Function to load the JSON back to Document objects
def load_documents(filename: str) -> List[Document]:
    """
    Load JSON file and convert back to LangChain Document objects.
    
    Args:
        filename: Name of the JSON file to load
        
    Returns:
        List of LangChain Document objects
    """
    with open(filename, 'r', encoding='utf-8') as f:
        documents_dict = json.load(f)
    
    documents = []
    for doc_dict in documents_dict:
        doc = Document(
            page_content=doc_dict["page_content"],
            metadata=doc_dict["metadata"]
        )
        documents.append(doc)
    
    return documents

def pretty_print_documents(docs: list[Document], max_content_length: int = 300) -> None:
    """
    Pretty print a list of Langchain Documents.

    Args:
        docs (list[Document]): The list of Document objects.
        max_content_length (int): Max length of page_content to display.
    """
    for i, doc in enumerate(docs, start=1):
        print(f"\n📄 Document {i}")
        print("-" * 40)
        
        content_preview = doc.page_content.strip()
        if len(content_preview) > max_content_length:
            content_preview = content_preview[:max_content_length] + "..."

        print(f"📑 Content:\n{content_preview}")
        print(f"\n🗂️ Metadata:\n{json.dumps(doc.metadata, indent=2, ensure_ascii=False)}")
        print("=" * 40)


def load_config(config_path: str) -> Dict:
    """
    Reads a JSON config file and returns its contents as a dictionary.

    Args:
        config_path (str): Path to the config.json file.

    Returns:
        dict: The parsed JSON configuration.
    """
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(path, "r", encoding="utf-8") as f:
        config = json.load(f)

    return config

def load_prompt_from_file(filename: str) -> str:
    """Load prompt from file."""
    try:
        with open(filename, "r", encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        logger.warning(f"Prompt file not found: {filename}")
        return ""



def save_documents_to_json(documents, filename="documents.json"):
    """
    Save a list of LangChain Document objects to a JSON file.
    
    Args:
        documents (list[Document]): List of LangChain Document objects.
        filename (str): Path to the JSON file to save.
    """
    # Convert each Document to a dictionary
    docs_as_dict = [
        {
            "page_content": doc.page_content,
            "metadata": doc.metadata
        }
        for doc in documents
    ]
    
    # Save to JSON file (UTF-8 for special characters)
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(docs_as_dict, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(documents)} documents to {filename}")

import os
import sys
import logging
from typing import Dict

# Optional imports to avoid crashes if not installed
try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    from transformers import AutoModel
except ImportError:
    AutoModel = None

import os
import sys
import logging

def get_embedding_vector_size(config: dict) -> dict:
    """
    Determine the output vector size of a given embedding model based on its name and provider,
    update the input config dictionary, and return it.

    Supported providers:
      - "openai"
      - "huggingface" or "sentence-transformers"

    Args:
        config (dict): Configuration dictionary with model info.

    Returns:
        dict: Updated configuration dictionary with "vector_size" key.
    """

    embedding_model = config.get("embedding_model")
    provider = config.get("embedding_model_provider", "").lower()
    cache_dir = config.get("model_cache_dir", "./models_cache")

    # Ensure logging is properly set up
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    if not embedding_model:
        logging.error("❌ 'embedding_model' is missing from config.")
        sys.exit(1)

    try:
        # --- Case 1: OpenAI Embedding Models ---
        if provider == "openai":
            try:
                from openai import OpenAI
            except ImportError:
                logging.error("❌ Missing dependency: install with `pip install openai`.")
                sys.exit(1)

            client = OpenAI()
            logging.info(f"🔍 Checking OpenAI model: {embedding_model}")

            # Generate a small test embedding to get dimension
            response = client.embeddings.create(
                model=embedding_model,
                input="test"
            )
            vector_size = len(response.data[0].embedding)

        # --- Case 2: Hugging Face / Sentence Transformers Models ---
        elif provider in {"huggingface", "sentence-transformers"}:
            try:
                from transformers import AutoModel
            except ImportError:
                logging.error("❌ Missing dependency: install with `pip install transformers`.")
                sys.exit(1)

            logging.info(f"🔍 Loading Hugging Face model: {embedding_model}")
            model = AutoModel.from_pretrained(embedding_model, cache_dir=cache_dir)
            vector_size = model.config.hidden_size

        # --- Unsupported provider ---
        else:
            logging.error(f"❌ Unsupported embedding provider: {provider}")
            sys.exit(1)

        # --- Update config with vector size ---
        config["vector_size"] = vector_size
        logging.info(f"✅ Vector size for '{embedding_model}': {vector_size}")

        return config

    except Exception as e:
        logging.error(f"❌ Failed to get embedding vector size: {e}")
        sys.exit(1)




def load_json_list(file_path: str) -> List[Any]:
    """
    Load and return a JSON list from a file.

    Args:
        file_path (str): Path to the JSON file.

    Returns:
        List[Any]: The JSON data as a Python list.

    Raises:
        SystemExit: If the file does not exist, is invalid JSON, or not a list.
    """
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, list):
            logging.error(f"JSON file '{file_path}' does not contain a list.")
            raise SystemExit(1)

        logging.info(f"Loaded {len(data)} items from {file_path}")
        return data

    except FileNotFoundError:
        logging.error(f"File not found: {file_path}")
        raise SystemExit(1)
    except json.JSONDecodeError as e:
        logging.error(f"Invalid JSON in file {file_path}: {e}")
        raise SystemExit(1)
    except Exception as e:
        logging.error(f"Unexpected error loading {file_path}: {e}")
        raise SystemExit(1)


#===============================================================================
# 
#=================================================================================



import json
from typing import Dict, Any

def build_chunk_index(file_path: str) -> Dict[str, Any]:
    """
    Load a JSON file containing a list of dictionaries and build a lookup
    dictionary keyed by each item's metadata.chunk_id.

    Args:
        file_path (str): Path to the JSON file containing a list of dicts.

    Returns:
        Dict[str, Any]: A dictionary where each key is the chunk_id, and
                        each value is the full dictionary corresponding to it.

    Example JSON structure:
    [
        {"metadata": {"chunk_id": "c1"}, "text": "..."},
        {"metadata": {"chunk_id": "c2"}, "text": "..."}
    ]
    """

    # Load the JSON data
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("Expected a JSON file containing a list of dictionaries")

    chunk_map = {}

    for item in data:
        # Safely extract nested key
        try:
            chunk_id = item["metadata"]["chunk_id"]
        except (KeyError, TypeError):
            continue  # skip malformed entries

        # Detect duplicates for safety (optional)
        if chunk_id in chunk_map:
            raise ValueError(f"Duplicate chunk_id found: {chunk_id}")

        chunk_map[chunk_id] = item

    return chunk_map




def extract_references(llm_response: str) -> Tuple[str, List[str]]:
    """
    Extracts reference sources from an LLM response and returns:
      - the cleaned text without the source line
      - a list of extracted reference IDs

    Handles multiple formats such as:
        Sources: [cc20231101-55]
        **Sources** : [cc20231101-55, cc20231101-45]
        sources : [abc123, xyz456]
    """

    # Regex pattern to capture references inside brackets after "Sources"
    # Handles variations in case, markdown bold (**Sources**), extra spaces, etc.
    pattern = re.compile(
        r"(?:\*\*)?\s*sources?\s*(?:\*\*)?\s*[:：]\s*\[(.*?)\]\s*$",
        re.IGNORECASE | re.MULTILINE
    )

    references = []
    match = pattern.search(llm_response)
    if match:
        # Split items by comma and strip whitespace
        refs_str = match.group(1)
        references = [ref.strip() for ref in refs_str.split(",") if ref.strip()]

        # Remove the entire matched "Sources" line from the text
        clean_text = pattern.sub("", llm_response).strip()
    else:
        clean_text = llm_response.strip()

    return clean_text, references




def generate_llm_references(cited_chunk_keys, CHUNK_DB):
    """
    Génère les sections Markdown pour un LLM RAG response :
    1. Citations des articles utilisés
    2. Références croisées citées dans ces articles
    """
    
    # Préparer les listes
    citations_list = []
    cross_refs_list = []
    
    print(f"\n\nCHUNK_DB.keys: {CHUNK_DB}\n\n") 
    for key in cited_chunk_keys:
        chunk = CHUNK_DB.get(key)
        print(f"\n\nkey: {key}\n\n")
        print(f"\n\nchunk: {chunk}\n\n")
        if not chunk:
            continue
        
        # -------------------
        # Section Citations
        # -------------------
        citation_template = Template(
            "**Article: {{ article_num }}, {{ act_name }} ({{ country }})** — • [Lien web]({{ web_link }})"
        )
        citation_text = citation_template.render(
            article_num=chunk["metadata"]["metadata"]["article"]["num"],
            act_name=chunk["metadata"]["act"]["name"],
            country=chunk["metadata"]["act"]["country"],
            web_link=chunk["metadata"]["link"]
        )
        citations_list.append(citation_text)
        
        # -------------------
        # Section Références croisées
        # -------------------
        references = chunk["metadata"].get("references", [])
        for ref in references:
            cross_ref_template = Template(
                "- [{{ ref_text }}]({{ ref_link }})"
            )
            cross_ref_text = cross_ref_template.render(
                ref_text=ref.get("reference_text", ""),
                ref_link=ref.get("link", "")
            )
            cross_refs_list.append(cross_ref_text)
    
    # Générer Markdown final
    markdown_template = Template("""
### Citations des articles utilisés

{% for c in citations %}
{{ c }}
{% endfor %}

### Références légales citées dans les articles

{% if cross_refs %}
{% for r in cross_refs %}
{{ r }}
{% endfor %}
{% else %}
Aucune référence croisée.
{% endif %}
""")
    
    final_md = markdown_template.render(
        citations=citations_list,
        cross_refs=cross_refs_list
    )
    
    return final_md


