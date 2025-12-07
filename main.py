"""
Main entry point for Batch Document Processor

This script processes 87 documents through an Anthropic LLM to identify critical facts,
evaluate accuracy against ground truth, and generate comprehensive performance metrics.

Usage:
    python main.py

Prerequisites:
    - ANTHROPIC_API_KEY environment variable must be set
    - Documents in test2/ folder
    - metadata.csv in test2/ folder
    - Required packages: anthropic, matplotlib
"""

import os
import sys
from pathlib import Path
from batch_processor import BatchDocumentProcessor


def main():
    """Main execution function"""
    print("=" * 80)
    print("BATCH DOCUMENT PROCESSOR")
    print("=" * 80)
    print()

    # Check for API key - first try environment variable
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # If not in environment, try reading from .api_key file
    if not api_key:
        api_key_file = Path(__file__).parent / ".api_key"
        if api_key_file.exists():
            with open(api_key_file, 'r') as f:
                api_key = f.read().strip()
                print(f"Using API key from: {api_key_file}")

    # If still no key, try to use default credentials (Claude Code environment)
    if not api_key:
        print("No explicit API key found - attempting to use default credentials...")
        print("(This works when running within Claude Code environment)")
        api_key = None  # Will let anthropic library use default auth

    # Verify paths
    base_dir = Path(__file__).parent
    documents_folder = base_dir / "test2"
    metadata_file = documents_folder / "metadata.csv"

    if not documents_folder.exists():
        print(f"ERROR: Documents folder not found: {documents_folder}")
        sys.exit(1)

    if not metadata_file.exists():
        print(f"ERROR: Metadata file not found: {metadata_file}")
        sys.exit(1)

    print(f"Documents folder: {documents_folder}")
    print(f"Metadata file: {metadata_file}")
    print()

    # Initialize processor
    try:
        processor = BatchDocumentProcessor(
            documents_folder=str(documents_folder),
            metadata_file=str(metadata_file),
            api_key=api_key,
            output_dir=str(base_dir / "output"),
            log_dir=str(base_dir / "logs")
        )

        # Run processing
        results = processor.run()

        print()
        print("=" * 80)
        print("SUCCESS: Processing completed!")
        print("=" * 80)
        print()
        print("Output files:")
        print(f"  1. CSV Results: {base_dir / 'output' / 'processing_results.csv'}")
        print(f"  2. Graph:       {base_dir / 'output' / 'processing_time_graph.png'}")
        print(f"  3. Summary:     {base_dir / 'output' / 'batch-document-processor_20251207_output.txt'}")
        print(f"  4. Log:         {base_dir / 'logs' / 'batch-document-processor_20251207_execution.log'}")
        print()

    except Exception as e:
        print(f"ERROR: Processing failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
