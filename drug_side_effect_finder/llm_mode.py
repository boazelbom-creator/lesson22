"""
LLM Full-Scan Mode: Process all documents through Claude API in batches.
"""

import logging
import time
from typing import List, Dict, Any
from anthropic import Anthropic
import anthropic

from config import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    MAX_TOKENS_PER_BATCH,
    CLAUDE_MAX_TOKENS,
    CLAUDE_TEMPERATURE,
    MAX_RETRIES,
    RETRY_DELAY,
    MAX_RETRY_DELAY
)
from document_processor import Document, DocumentProcessor

logger = logging.getLogger(__name__)


class LLMModeFinder:
    """Find drug side effects using full-document LLM analysis."""

    def __init__(self, api_key: str = ANTHROPIC_API_KEY):
        """
        Initialize LLM mode finder.

        Args:
            api_key: Anthropic API key
        """
        if not api_key:
            raise ValueError("Anthropic API key not provided")

        self.client = Anthropic(api_key=api_key)
        self.doc_processor = DocumentProcessor()
        self.total_input_tokens = 0
        self.total_output_tokens = 0

        logger.info(f"Initialized LLMModeFinder with model: {CLAUDE_MODEL}")

    def find_side_effects(self, documents: List[Document], disease: str) -> Dict[str, Any]:
        """
        Find drug side effects related to a disease across all documents.

        Args:
            documents: List of documents to analyze
            disease: Disease name to search for

        Returns:
            Dictionary containing results and metadata
        """
        start_time = time.time()

        # Batch documents to fit within token limits
        batches = self.doc_processor.batch_documents(documents, MAX_TOKENS_PER_BATCH)
        logger.info(f"Processing {len(documents)} documents in {len(batches)} batches")

        all_findings = []

        for batch_idx, batch in enumerate(batches, 1):
            logger.info(f"Processing batch {batch_idx}/{len(batches)} "
                       f"({len(batch)} documents)")

            batch_findings = self._process_batch(batch, disease, batch_idx)
            all_findings.extend(batch_findings)

        # Deduplicate and aggregate findings
        aggregated_results = self._aggregate_findings(all_findings)

        processing_time = time.time() - start_time

        return {
            "mode": "llm",
            "disease": disease,
            "results": aggregated_results,
            "metadata": {
                "total_documents_processed": len(documents),
                "batches_processed": len(batches),
                "processing_time_seconds": round(processing_time, 2),
                "tokens_used": {
                    "input": self.total_input_tokens,
                    "output": self.total_output_tokens,
                    "total": self.total_input_tokens + self.total_output_tokens
                }
            }
        }

    def _process_batch(self, batch: List[Document], disease: str,
                      batch_num: int, retry_count: int = 0) -> List[Dict[str, Any]]:
        """
        Process a batch of documents through Claude API.

        Args:
            batch: List of documents in this batch
            disease: Disease name
            batch_num: Batch number for logging
            retry_count: Current retry attempt

        Returns:
            List of findings from this batch
        """
        # Construct batch content
        batch_content = self._build_batch_content(batch)
        prompt = self._build_prompt(disease, batch_content)

        try:
            response = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=CLAUDE_MAX_TOKENS,
                temperature=CLAUDE_TEMPERATURE,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            # Track token usage
            self.total_input_tokens += response.usage.input_tokens
            self.total_output_tokens += response.usage.output_tokens

            logger.info(f"Batch {batch_num} completed. "
                       f"Tokens: {response.usage.input_tokens} in, "
                       f"{response.usage.output_tokens} out")

            # Parse response
            findings = self._parse_response(response.content[0].text, batch)

            return findings

        except anthropic.RateLimitError as e:
            if retry_count < MAX_RETRIES:
                delay = min(RETRY_DELAY * (2 ** retry_count), MAX_RETRY_DELAY)
                logger.warning(f"Rate limit hit, retrying batch {batch_num} in {delay}s")
                time.sleep(delay)
                return self._process_batch(batch, disease, batch_num, retry_count + 1)
            else:
                logger.error(f"Batch {batch_num} failed after {MAX_RETRIES} retries")
                raise

        except Exception as e:
            logger.error(f"Error processing batch {batch_num}: {e}")
            if retry_count < MAX_RETRIES:
                delay = min(RETRY_DELAY * (2 ** retry_count), MAX_RETRY_DELAY)
                logger.warning(f"Retrying batch {batch_num} in {delay}s")
                time.sleep(delay)
                return self._process_batch(batch, disease, batch_num, retry_count + 1)
            raise

    def _build_batch_content(self, batch: List[Document]) -> str:
        """
        Build formatted content string from batch of documents.

        Args:
            batch: List of documents

        Returns:
            Formatted string with all document contents
        """
        parts = []
        for doc in batch:
            parts.append(f"=== DOCUMENT: {doc.filename} ===\n{doc.content}\n")

        return "\n".join(parts)

    def _build_prompt(self, disease: str, batch_content: str) -> str:
        """
        Build the prompt for Claude API.

        Args:
            disease: Disease name
            batch_content: Formatted document content

        Returns:
            Complete prompt string
        """
        return f"""You are a medical information specialist analyzing medical documents for drug side effects.

Your task: Identify ALL drug side effects related to {disease} mentioned in the documents below.

For each side effect you find:
1. Provide a clear description of the side effect
2. List the exact document filename(s) where it was mentioned
3. Include the drug name if explicitly mentioned
4. Include relevant context or quotes from the document

Output your findings in the following structured format:

FINDING #1
Side Effect: [Clear description]
Document(s): [Exact filename(s), comma-separated]
Drug: [Drug name if mentioned, otherwise "Not specified"]
Context: [Brief relevant quote or context from the document]

FINDING #2
...

If no side effects related to {disease} are found, respond with: "NO FINDINGS"

IMPORTANT:
- Only include side effects explicitly mentioned in the documents
- Be precise about which documents contain each finding
- Include ALL relevant findings, even if they appear similar
- Use the exact document filenames as shown in the === DOCUMENT: === headers

Documents to analyze:

{batch_content}"""

    def _parse_response(self, response_text: str, batch: List[Document]) -> List[Dict[str, Any]]:
        """
        Parse Claude's response into structured findings.

        Args:
            response_text: Response text from Claude
            batch: Documents in this batch (for validation)

        Returns:
            List of finding dictionaries
        """
        findings = []

        # Check for no findings
        if "NO FINDINGS" in response_text.upper():
            logger.info("No findings in this batch")
            return findings

        # Split by FINDING markers
        parts = response_text.split("FINDING #")

        for part in parts[1:]:  # Skip first empty part
            try:
                finding = self._parse_single_finding(part)
                if finding:
                    findings.append(finding)
            except Exception as e:
                logger.warning(f"Failed to parse finding: {e}")
                continue

        logger.info(f"Parsed {len(findings)} findings from batch")
        return findings

    def _parse_single_finding(self, finding_text: str) -> Dict[str, Any]:
        """
        Parse a single finding from response text.

        Args:
            finding_text: Text of one finding

        Returns:
            Finding dictionary or None if parsing fails
        """
        lines = finding_text.strip().split('\n')
        finding = {
            "side_effect": "",
            "documents": [],
            "drug": "Not specified",
            "context": ""
        }

        for line in lines:
            line = line.strip()
            if line.startswith("Side Effect:"):
                finding["side_effect"] = line.replace("Side Effect:", "").strip()
            elif line.startswith("Document(s):"):
                docs = line.replace("Document(s):", "").strip()
                finding["documents"] = [d.strip() for d in docs.split(',')]
            elif line.startswith("Drug:"):
                finding["drug"] = line.replace("Drug:", "").strip()
            elif line.startswith("Context:"):
                finding["context"] = line.replace("Context:", "").strip()

        # Validate finding has minimum required fields
        if finding["side_effect"] and finding["documents"]:
            return finding

        return None

    def _aggregate_findings(self, all_findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Aggregate and deduplicate findings from multiple batches.

        Args:
            all_findings: All findings from all batches

        Returns:
            Deduplicated and aggregated findings
        """
        # Group by side effect description (case-insensitive)
        grouped = {}

        for finding in all_findings:
            key = finding["side_effect"].lower().strip()

            if key in grouped:
                # Merge documents
                existing_docs = set(grouped[key]["documents"])
                new_docs = set(finding["documents"])
                grouped[key]["documents"] = sorted(list(existing_docs | new_docs))

                # Keep drug info if available
                if finding["drug"] != "Not specified":
                    grouped[key]["drug"] = finding["drug"]

                # Append context if different
                if finding["context"] and finding["context"] not in grouped[key]["context"]:
                    grouped[key]["context"] += " | " + finding["context"]
            else:
                grouped[key] = finding.copy()

        aggregated = list(grouped.values())
        logger.info(f"Aggregated {len(all_findings)} findings into {len(aggregated)} unique findings")

        return aggregated
