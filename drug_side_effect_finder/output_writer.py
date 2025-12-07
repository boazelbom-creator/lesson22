"""
Output formatting and file writing utilities.
"""

import json
import logging
from typing import Dict, Any
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


class OutputWriter:
    """Handles formatting and writing of results to files."""

    @staticmethod
    def format_results_as_text(results: Dict[str, Any]) -> str:
        """
        Format results as human-readable text.

        Args:
            results: Results dictionary from LLM or RAG mode

        Returns:
            Formatted text string
        """
        lines = []

        # Header
        lines.append("=" * 80)
        lines.append("DRUG SIDE EFFECT FINDER - RESULTS")
        lines.append("=" * 80)
        lines.append("")

        # Metadata
        lines.append(f"Mode: {results['mode'].upper()}")
        lines.append(f"Disease: {results['disease']}")
        lines.append(f"Timestamp: {results.get('timestamp', datetime.now().isoformat())}")
        lines.append("")

        # Processing information
        metadata = results.get('metadata', {})
        lines.append("-" * 80)
        lines.append("PROCESSING INFORMATION")
        lines.append("-" * 80)
        lines.append(f"Total Documents Processed: {metadata.get('total_documents_processed', 'N/A')}")

        if results['mode'] == 'llm':
            lines.append(f"Batches Processed: {metadata.get('batches_processed', 'N/A')}")
        elif results['mode'] == 'rag':
            lines.append(f"Chunks Indexed: {metadata.get('chunks_indexed', 'N/A')}")
            lines.append(f"Chunks Retrieved: {metadata.get('chunks_retrieved', 'N/A')}")
            lines.append(f"Embedding Time: {metadata.get('embedding_time_seconds', 'N/A')}s")
            lines.append(f"Retrieval Time: {metadata.get('retrieval_time_seconds', 'N/A')}s")

        lines.append(f"Processing Time: {metadata.get('processing_time_seconds', 'N/A')}s")
        lines.append("")

        # Token usage
        tokens = metadata.get('tokens_used', {})
        lines.append("Token Usage:")
        lines.append(f"  Input Tokens: {tokens.get('input', 'N/A'):,}")
        lines.append(f"  Output Tokens: {tokens.get('output', 'N/A'):,}")
        lines.append(f"  Total Tokens: {tokens.get('total', 'N/A'):,}")
        lines.append("")

        # Findings
        findings = results.get('results', [])
        lines.append("-" * 80)
        lines.append(f"FINDINGS ({len(findings)} total)")
        lines.append("-" * 80)
        lines.append("")

        if not findings:
            lines.append("No side effects related to the specified disease were found.")
        else:
            for i, finding in enumerate(findings, 1):
                lines.append(f"FINDING #{i}")
                lines.append(f"  Side Effect: {finding.get('side_effect', 'N/A')}")
                lines.append(f"  Document(s): {', '.join(finding.get('documents', ['N/A']))}")
                lines.append(f"  Drug: {finding.get('drug', 'Not specified')}")

                if 'confidence' in finding:
                    lines.append(f"  Confidence: {finding['confidence']}")

                context = finding.get('context', '')
                if context:
                    # Wrap long context
                    max_width = 70
                    if len(context) > max_width:
                        wrapped = []
                        words = context.split()
                        current_line = "  Context: "
                        for word in words:
                            if len(current_line) + len(word) + 1 <= max_width + 11:
                                current_line += word + " "
                            else:
                                wrapped.append(current_line.rstrip())
                                current_line = "           " + word + " "
                        wrapped.append(current_line.rstrip())
                        lines.extend(wrapped)
                    else:
                        lines.append(f"  Context: {context}")

                lines.append("")

        lines.append("=" * 80)
        lines.append("END OF REPORT")
        lines.append("=" * 80)

        return "\n".join(lines)

    @staticmethod
    def format_results_as_json(results: Dict[str, Any]) -> str:
        """
        Format results as JSON.

        Args:
            results: Results dictionary

        Returns:
            JSON string
        """
        # Add timestamp if not present
        if 'timestamp' not in results:
            results['timestamp'] = datetime.now().isoformat()

        return json.dumps(results, indent=2)

    @staticmethod
    def write_to_file(content: str, filepath: str) -> None:
        """
        Write content to a file.

        Args:
            content: Content to write
            filepath: Path to output file
        """
        # Create directory if it doesn't exist
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)

        logger.info(f"Results written to: {filepath}")

    @staticmethod
    def write_results(results: Dict[str, Any], output_path: str,
                     format: str = 'text') -> None:
        """
        Write results to file in specified format.

        Args:
            results: Results dictionary
            output_path: Path to output file
            format: Output format ('text' or 'json')
        """
        if format == 'json':
            content = OutputWriter.format_results_as_json(results)
        else:
            content = OutputWriter.format_results_as_text(results)

        OutputWriter.write_to_file(content, output_path)

    @staticmethod
    def create_execution_log(results: Dict[str, Any], log_path: str) -> None:
        """
        Create detailed execution log.

        Args:
            results: Results dictionary
            log_path: Path to log file
        """
        lines = []

        lines.append(f"Execution Log - {datetime.now().isoformat()}")
        lines.append("=" * 80)
        lines.append("")

        # Configuration
        lines.append("CONFIGURATION:")
        lines.append(f"  Mode: {results['mode']}")
        lines.append(f"  Disease: {results['disease']}")
        lines.append("")

        # Metrics
        metadata = results.get('metadata', {})
        lines.append("METRICS:")
        lines.append(f"  Documents Processed: {metadata.get('total_documents_processed', 'N/A')}")

        if results['mode'] == 'rag':
            lines.append(f"  Chunks Indexed: {metadata.get('chunks_indexed', 'N/A')}")
            lines.append(f"  Chunks Retrieved: {metadata.get('chunks_retrieved', 'N/A')}")
            lines.append(f"  Embedding Time: {metadata.get('embedding_time_seconds', 'N/A')}s")
            lines.append(f"  Retrieval Time: {metadata.get('retrieval_time_seconds', 'N/A')}s")
        elif results['mode'] == 'llm':
            lines.append(f"  Batches Processed: {metadata.get('batches_processed', 'N/A')}")

        lines.append(f"  Total Processing Time: {metadata.get('processing_time_seconds', 'N/A')}s")
        lines.append("")

        # Token usage
        tokens = metadata.get('tokens_used', {})
        lines.append("TOKEN USAGE:")
        lines.append(f"  Input Tokens: {tokens.get('input', 0):,}")
        lines.append(f"  Output Tokens: {tokens.get('output', 0):,}")
        lines.append(f"  Total Tokens: {tokens.get('total', 0):,}")
        lines.append("")

        # Cost estimation (approximate)
        # Claude Sonnet pricing (approximate): $3 per million input tokens, $15 per million output tokens
        input_cost = (tokens.get('input', 0) / 1_000_000) * 3
        output_cost = (tokens.get('output', 0) / 1_000_000) * 15
        total_cost = input_cost + output_cost

        lines.append("ESTIMATED COST (USD):")
        lines.append(f"  Input Cost: ${input_cost:.4f}")
        lines.append(f"  Output Cost: ${output_cost:.4f}")
        lines.append(f"  Total Cost: ${total_cost:.4f}")
        lines.append("")

        # Results summary
        findings = results.get('results', [])
        lines.append("RESULTS SUMMARY:")
        lines.append(f"  Total Findings: {len(findings)}")

        if findings:
            unique_docs = set()
            unique_drugs = set()
            for finding in findings:
                unique_docs.update(finding.get('documents', []))
                drug = finding.get('drug', 'Not specified')
                if drug != 'Not specified':
                    unique_drugs.add(drug)

            lines.append(f"  Unique Documents with Findings: {len(unique_docs)}")
            lines.append(f"  Unique Drugs Mentioned: {len(unique_drugs)}")

            if unique_drugs:
                lines.append(f"  Drugs: {', '.join(sorted(unique_drugs))}")

        lines.append("")
        lines.append("=" * 80)
        lines.append("END OF LOG")

        content = "\n".join(lines)
        OutputWriter.write_to_file(content, log_path)
