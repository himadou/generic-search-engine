# domain_logic.py
from collections import defaultdict
import json
import re
import logging
import markdown

from markdown_conversion import markdown_to_html


logging.basicConfig(level=logging.INFO)


PATTERN = r'"ruleId"\s*:\s*(\d+)'

def extract_rule_id(text: str):
    match = re.search(PATTERN, text)
    if match:
        rule_id = int(match.group(1))
        logging.info(f"ruleId found: {rule_id}")
        return rule_id
    else:
        logging.warning("ruleId pattern not found in text.")
        return None




# Two-level registry
domain_logic = defaultdict(dict)


def register(domain: str, task: str):
    """
    Decorator to register a function under domain/task.
    """
    def decorator(func):
        domain_logic[domain][task] = func
        return func
    return decorator


# ---- Example registered functions ----

# @register("bmi", "calculate")
# def bmi_calculate(weight, height):
#     return weight / (height ** 2)


def parse_json_from_string(text: str) -> dict:
    """
    Extract the first JSON object from a string and return it as a Python dict.
    Works even if the string contains the word 'json' or code-block markers.
    """

    # Find the first {...} block using a non-greedy regex
    match = re.search(r'\{.*\}', text, flags=re.S)

    if not match:
        raise ValueError("No JSON object found in the string.")

    json_str = match.group(0)

    # Parse JSON — Python handles UTF-8 / non-ASCII automatically
    return json.loads(json_str)


REQUIRED_KEYS = {
    "fiabiliteDeIMC",
    "estimationRisque",
    "interpretation",
    "propositions",
}

@register("bmi", "response_processing")
def bmi_response_processing(llm_response, payload):
    """
    Process BMI LLM response: parse JSON, validate, convert markdown to HTML.
    
    Returns:
        dict: Processed response with markdown/HTML based on output format
        None: If parsing or validation fails
    """
    rule_id = extract_rule_id(payload.query)
    
    # Parse JSON from both response and query
    try:
        llm_data = parse_json_from_string(llm_response)
        query_data = parse_json_from_string(payload.query)
    except Exception as e:
        logging.error(f"ruleId={rule_id} → Failed to parse JSON: {e}")
        return None
    
    # Validate required keys
    missing_keys = REQUIRED_KEYS.difference(llm_data.keys())
    if missing_keys:
        logging.error(f"ruleId={rule_id} → Missing required keys: {sorted(missing_keys)}")
        return None
    
    # Convert markdown fields to HTML
    for field in ("interpretation", "propositions"):
        if field in llm_data:
            llm_data[field] = markdown_to_html(llm_data[field])
    
    # Build response structure
    query_data["sortie"] = llm_data
    
    # Return based on output format
    if payload.output == "api":
        markdown_response = parse_json_from_string(payload.query)
        markdown_response["sortie"] = parse_json_from_string(llm_response)
        return {
            "markdown": markdown_response,
            "html": query_data
        }
    
    return llm_data


# @register("bmi", "response_processing")
# def bmi_response_processing(llm_response, payload):
#     query = payload.query
#     output = payload.output
#     rule_id = extract_rule_id(query)
#     markdown_response = None
#     try:
#         json_llm_response = parse_json_from_string(llm_response)
#         json_query = parse_json_from_string(query)
#         markdown_response =  json_query
#         markdown_response["sortie"] = json_llm_response

#     except Exception as e:
#         logging.error(f"ruleId={rule_id} → failed to parse JSON: {e}")
#         return None

#     missing = REQUIRED_KEYS.difference(json_llm_response.keys())

#     if missing:
#         logging.error(
#             f"ruleId={rule_id} → JSON missing required keys: {sorted(missing)}"
#         )
#         return None
    
#     # --- Convert Markdown fields to HTML ---
#     for key in ("interpretation", "propositions"):
#         value = json_llm_response.get(key)
#         json_llm_response[key] = markdown_to_html(value)
    
#     json_query["sortie"] = json_llm_response
#     print(f"\n\njson_llm_response {json_llm_response}\n\n")
#     print(f"\n\n query { query}\n\n")
#     print(f"\n\n json_query { json_query}\n\n")

#     if output == "api":
#         result = {}
#         result["markdown"] = markdown_response
#         result["html"] = json_query
#         return result

#     return json_llm_response


