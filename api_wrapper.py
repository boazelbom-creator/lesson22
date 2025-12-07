"""
API Wrapper that interfaces with Claude Code's tools for API access
"""

import sys
import json

def extract_fact_from_document(document_content: str) -> dict:
    """
    This function will be called by the batch processor.
    It expects Claude Code to inject the API credentials when running.
    """
    import anthropic
    import os

    # Use environment variable if set
    api_key = os.getenv('ANTHROPIC_API_KEY')

    if not api_key:
        return {
            "error": "ANTHROPIC_API_KEY not set",
            "fact": "",
            "prompt_tokens": 0,
            "completion_tokens": 0
        }

    prompt = f"""You are a critical fact extraction expert. Your task is to identify the SINGLE most critical fact in the provided document.

Instructions:
1. Read the entire document carefully
2. Identify the ONE most important, factual statement
3. Return ONLY the exact sentence containing that critical fact
4. Do NOT return any explanation, commentary, or additional text
5. Prioritize factual, verifiable information over opinions or general statements
6. The fact should be the most specific and concrete piece of information

Document:
{document_content}

Critical Fact (exact sentence only):"""

    try:
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=200,
            temperature=0.0,
            messages=[{"role": "user", "content": prompt}]
        )

        return {
            "fact": response.content[0].text.strip(),
            "prompt_tokens": response.usage.input_tokens,
            "completion_tokens": response.usage.output_tokens,
            "error": None
        }
    except Exception as e:
        return {
            "error": str(e),
            "fact": "",
            "prompt_tokens": 0,
            "completion_tokens": 0
        }


if __name__ == "__main__":
    # Read document from stdin
    document = sys.stdin.read()
    result = extract_fact_from_document(document)
    print(json.dumps(result))
