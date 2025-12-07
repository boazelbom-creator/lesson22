#!/usr/bin/env python3
"""
Demo script showing how to use the Drug Side Effect Finder
"""

import os
import sys

def print_section(title):
    """Print a formatted section header."""
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80 + "\n")

def main():
    print_section("DRUG SIDE EFFECT FINDER - DEMO")

    print("This application searches medical documents for drug side effects")
    print("related to specific diseases using two approaches:\n")

    print("1. LLM FULL-SCAN MODE")
    print("   - Processes all documents through Claude API")
    print("   - Comprehensive analysis")
    print("   - Higher token usage\n")

    print("2. RAG MODE")
    print("   - Uses vector similarity for retrieval")
    print("   - More efficient for large collections")
    print("   - Lower token usage after indexing\n")

    print_section("SETUP INSTRUCTIONS")

    print("1. Install dependencies:")
    print("   pip install -r requirements.txt\n")

    print("2. Set up API keys:")
    print("   cp .env.example .env")
    print("   # Edit .env and add your keys\n")

    print("3. Prepare medical documents:")
    print("   Place .txt files in a directory (e.g., test3/)\n")

    print_section("EXAMPLE COMMANDS")

    examples = [
        ("Search for influenza-related side effects (LLM mode)",
         'python main.py --mode llm --disease "influenza" --directory test3'),

        ("Search using RAG mode for diabetes",
         'python main.py --mode rag --disease "diabetes" --directory test3'),

        ("Save results as JSON",
         'python main.py --mode llm --disease "cancer" --format json --output results.json'),

        ("Rebuild RAG index",
         'python main.py --mode rag --disease "hypertension" --rebuild-index'),

        ("Enable verbose logging",
         'python main.py --mode llm --disease "infection" --verbose'),
    ]

    for i, (desc, cmd) in enumerate(examples, 1):
        print(f"{i}. {desc}:")
        print(f"   {cmd}\n")

    print_section("OUTPUT FILES")

    print("The application generates two files:")
    print("1. Results file - Findings with document citations")
    print("2. Execution log - Processing metrics and token usage\n")

    print("Default locations:")
    print("  - output/drug-side-effect-finder_TIMESTAMP_output.txt")
    print("  - logs/drug-side-effect-finder_TIMESTAMP_execution.log\n")

    print_section("TESTING THE APPLICATION")

    print("To test if everything is set up correctly:\n")
    print("python main.py --mode llm --disease \"test\" --directory test3\n")
    print("This will process the documents and show token usage.\n")

    print_section("TROUBLESHOOTING")

    issues = [
        ("API key errors", "Check that .env file exists and contains valid keys"),
        ("Import errors", "Run: pip install -r requirements.txt"),
        ("Directory not found", "Verify the --directory path is correct"),
        ("Rate limits", "The app handles retries automatically"),
    ]

    for issue, solution in issues:
        print(f"- {issue}")
        print(f"  Solution: {solution}\n")

    print_section("NEXT STEPS")

    print("1. Set up your API keys in .env")
    print("2. Run a test query")
    print("3. Review the output files")
    print("4. Adjust parameters as needed\n")

    print("For detailed documentation, see README.md\n")

if __name__ == "__main__":
    main()
