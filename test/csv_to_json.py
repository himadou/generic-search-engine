"""
Convert questions CSV to JSON format.
Extracts question and response columns and saves as JSON list.
"""

import csv
import json
from pathlib import Path
from typing import List, Dict


def csv_to_json_questions(
    csv_file: str = "questions.csv",
    json_file: str = "questions.json"
) -> List[Dict[str, str]]:
    """
    Convert CSV file with questions to JSON format.
    
    Reads a CSV file with delimiter '|' and extracts the 'question' and 'response'
    columns, then saves them as a JSON list.
    
    Args:
        csv_file: Path to input CSV file (default: "questions.csv")
        json_file: Path to output JSON file (default: "questions.json")
    
    Returns:
        List of dictionaries with 'question' and 'response' keys
    
    Example CSV format:
        question|article_num|is_retrieved|is_response_right|response
        What is X?|Art. 1|true|true|X is...
        How to Y?|Art. 2|true|false|Y can be...
    
    Example JSON output:
        [
            {"question": "What is X?", "response": "X is..."},
            {"question": "How to Y?", "response": "Y can be..."}
        ]
    """
    questions_list = []
    
    try:
        # Read CSV file with pipe delimiter
        with open(csv_file, 'r', encoding='utf-8') as f:
            # Use pipe as delimiter
            reader = csv.DictReader(f, delimiter='|')
            
            # Extract question and response from each row
            for row in reader:
                question = row.get('question', '').strip()
                response = row.get('response', '').strip()
                
                # Only add if both question and response exist
                if question or response:
                    questions_list.append({
                        "question": question,
                        "response": response
                    })
        
        # Save to JSON file
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(questions_list, f, indent=2, ensure_ascii=False)
        
        print(f"✓ Successfully converted {len(questions_list)} questions")
        print(f"  Input:  {csv_file}")
        print(f"  Output: {json_file}")
        
        return questions_list
        
    except FileNotFoundError:
        print(f"✗ Error: File '{csv_file}' not found")
        return []
    except KeyError as e:
        print(f"✗ Error: Required column {e} not found in CSV")
        return []
    except Exception as e:
        print(f"✗ Error: {e}")
        return []


def csv_to_json_questions_with_validation(
    csv_file: str = "questions.csv",
    json_file: str = "questions.json",
    skip_empty: bool = True
) -> List[Dict[str, str]]:
    """
    Convert CSV to JSON with additional validation options.
    
    Args:
        csv_file: Path to input CSV file
        json_file: Path to output JSON file
        skip_empty: If True, skip rows where question or response is empty
    
    Returns:
        List of dictionaries with 'question' and 'response' keys
    """
    questions_list = []
    skipped_count = 0
    
    try:
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter='|')
            
            for row_num, row in enumerate(reader, start=2):  # Start at 2 (header is 1)
                question = row.get('question', '').strip()
                response = row.get('response', '').strip()
                
                # Skip empty rows if requested
                if skip_empty and (not question or not response):
                    skipped_count += 1
                    continue
                
                questions_list.append({
                    "question": question,
                    "response": response
                })
        
        # Save to JSON
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(questions_list, f, indent=2, ensure_ascii=False)
        
        print(f"✓ Successfully converted {len(questions_list)} questions")
        if skipped_count > 0:
            print(f"  Skipped {skipped_count} empty rows")
        print(f"  Input:  {csv_file}")
        print(f"  Output: {json_file}")
        
        return questions_list
        
    except FileNotFoundError:
        print(f"✗ Error: File '{csv_file}' not found")
        return []
    except KeyError as e:
        print(f"✗ Error: Required column {e} not found in CSV")
        return []
    except Exception as e:
        print(f"✗ Error: {e}")
        return []


# Example usage and testing
if __name__ == "__main__":
    csv_to_json_questions()
    