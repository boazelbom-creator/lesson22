#!/usr/bin/env python3
"""
Drug Side Effect Finder - Main Entry Point

Search medical documents for drug side effects related to specific diseases
using LLM full-scan or RAG (Retrieval-Augmented Generation) mode.
"""

import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional
from dotenv import load_dotenv

from config import (
    ANTHROPIC_API_KEY,
    OPENAI_API_KEY,
    OUTPUT_DIR,
    LOGS_DIR,
    LOG_FORMAT,
    LOG_DATE_FORMAT
)
from document_processor import DocumentProcessor
from llm_mode import LLMModeFinder
from rag_mode import RAGModeFinder
from output_writer import OutputWriter


def setup_logging(log_file: Optional[str] = None, verbose: bool = False) -> None:
    """
    Configure logging for the application.

    Args:
        log_file: Path to log file (if None, logs to console only)
        verbose: Enable debug logging
    """
    level = logging.DEBUG if verbose else logging.INFO

    # Create formatters and handlers
    formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.addHandler(console_handler)

    # File handler if log file specified
    if log_file:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)


def validate_environment() -> bool:
    """
    Validate that required API keys are set.

    Returns:
        True if validation passes, False otherwise
    """
    errors = []

    if not ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY environment variable not set")

    # OpenAI key only needed for RAG mode, but good to check
    if not OPENAI_API_KEY:
        logging.warning("OPENAI_API_KEY not set - RAG mode will not work")

    if errors:
        for error in errors:
            logging.error(error)
        return False

    return True


def run_llm_mode(directory: str, disease: str) -> dict:
    """
    Run drug side effect search in LLM full-scan mode.

    Args:
        directory: Path to directory containing medical documents
        disease: Disease name to search for

    Returns:
        Results dictionary
    """
    logging.info("=" * 80)
    logging.info("RUNNING LLM FULL-SCAN MODE")
    logging.info("=" * 80)

    # Load documents
    doc_processor = DocumentProcessor()
    documents = doc_processor.load_documents(directory)

    logging.info(f"Loaded {len(documents)} documents")
    total_tokens = sum(doc.token_count for doc in documents)
    logging.info(f"Total tokens across all documents: {total_tokens:,}")

    # Run LLM mode
    finder = LLMModeFinder()
    results = finder.find_side_effects(documents, disease)

    # Add timestamp
    results['timestamp'] = datetime.now().isoformat()

    return results


def run_rag_mode(directory: str, disease: str, rebuild_index: bool = False) -> dict:
    """
    Run drug side effect search in RAG mode.

    Args:
        directory: Path to directory containing medical documents
        disease: Disease name to search for
        rebuild_index: Whether to rebuild the vector index

    Returns:
        Results dictionary
    """
    logging.info("=" * 80)
    logging.info("RUNNING RAG MODE")
    logging.info("=" * 80)

    if not OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY required for RAG mode (for embeddings)")

    # Load documents
    doc_processor = DocumentProcessor()
    documents = doc_processor.load_documents(directory)

    logging.info(f"Loaded {len(documents)} documents")

    # Run RAG mode
    finder = RAGModeFinder(rebuild_index=rebuild_index)
    results = finder.find_side_effects(documents, disease)

    # Add timestamp
    results['timestamp'] = datetime.now().isoformat()

    return results


def main():
    """Main entry point for the application."""
    parser = argparse.ArgumentParser(
        description="Search medical documents for drug side effects related to specific diseases",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run LLM mode to search for influenza-related side effects
  python main.py --mode llm --disease "influenza" --directory test3

  # Run RAG mode with custom output file
  python main.py --mode rag --disease "diabetes" --output results.json

  # Rebuild RAG index
  python main.py --mode rag --disease "cancer" --rebuild-index

  # Enable verbose logging
  python main.py --mode llm --disease "hypertension" --verbose
        """
    )

    parser.add_argument(
        "--mode",
        required=True,
        choices=["llm", "rag"],
        help="Processing mode: 'llm' for full-scan, 'rag' for retrieval-augmented generation"
    )

    parser.add_argument(
        "--directory",
        default="test3",
        help="Directory containing medical documents (default: test3)"
    )

    parser.add_argument(
        "--disease",
        required=True,
        help="Disease name to search for (e.g., 'influenza', 'diabetes')"
    )

    parser.add_argument(
        "--output",
        help="Output file path (default: output/drug-side-effect-finder_TIMESTAMP_output.txt)"
    )

    parser.add_argument(
        "--log",
        help="Log file path (default: logs/drug-side-effect-finder_TIMESTAMP_execution.log)"
    )

    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)"
    )

    parser.add_argument(
        "--rebuild-index",
        action="store_true",
        help="Rebuild ChromaDB index (RAG mode only)"
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose debug logging"
    )

    args = parser.parse_args()

    # Load environment variables from .env file
    load_dotenv()

    # Setup default output paths if not specified
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if not args.output:
        ext = "json" if args.format == "json" else "txt"
        args.output = f"{OUTPUT_DIR}/drug-side-effect-finder_{timestamp}_output.{ext}"

    if not args.log:
        args.log = f"{LOGS_DIR}/drug-side-effect-finder_{timestamp}_execution.log"

    # Setup logging
    setup_logging(log_file=args.log, verbose=args.verbose)

    logging.info("Drug Side Effect Finder Starting")
    logging.info(f"Mode: {args.mode.upper()}")
    logging.info(f"Disease: {args.disease}")
    logging.info(f"Directory: {args.directory}")
    logging.info(f"Output: {args.output}")
    logging.info(f"Log: {args.log}")

    # Validate environment
    if not validate_environment():
        logging.error("Environment validation failed")
        sys.exit(1)

    # Validate directory exists
    if not Path(args.directory).exists():
        logging.error(f"Directory does not exist: {args.directory}")
        sys.exit(1)

    try:
        # Run selected mode
        if args.mode == "llm":
            results = run_llm_mode(args.directory, args.disease)
        else:  # rag mode
            results = run_rag_mode(args.directory, args.disease, args.rebuild_index)

        # Write results
        logging.info("=" * 80)
        logging.info("WRITING RESULTS")
        logging.info("=" * 80)

        OutputWriter.write_results(results, args.output, format=args.format)
        OutputWriter.create_execution_log(results, args.log)

        # Print summary
        findings_count = len(results.get('results', []))
        processing_time = results.get('metadata', {}).get('processing_time_seconds', 'N/A')
        total_tokens = results.get('metadata', {}).get('tokens_used', {}).get('total', 'N/A')

        logging.info("=" * 80)
        logging.info("EXECUTION COMPLETE")
        logging.info("=" * 80)
        logging.info(f"Findings: {findings_count}")
        logging.info(f"Processing Time: {processing_time}s")
        logging.info(f"Total Tokens: {total_tokens:,}" if isinstance(total_tokens, int) else f"Total Tokens: {total_tokens}")
        logging.info(f"Results saved to: {args.output}")
        logging.info(f"Log saved to: {args.log}")

        sys.exit(0)

    except KeyboardInterrupt:
        logging.warning("Process interrupted by user")
        sys.exit(130)

    except Exception as e:
        logging.exception(f"Error during execution: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
