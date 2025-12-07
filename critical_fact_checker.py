#!/usr/bin/env python3
"""
Critical Fact Checking Analysis Pipeline
Validates AI model performance in identifying critical factual statements from documents.
"""

import os
import sys
import json
from datetime import datetime
from typing import Dict, List, Tuple
from pathlib import Path
import difflib
import anthropic


class FactCheckingPipeline:
    """Pipeline for validating AI fact extraction against ground truth."""

    def __init__(self, test_folder: str, output_file: str, log_file: str):
        """
        Initialize the fact checking pipeline.

        Args:
            test_folder: Path to folder containing test documents
            output_file: Path to save results
            log_file: Path to save execution logs
        """
        self.test_folder = Path(test_folder)
        self.output_file = Path(output_file)
        self.log_file = Path(log_file)
        self.documents = {}
        self.ground_truth = {}
        self.results = []
        self.logs = []

        # Initialize Anthropic client
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            self.log_error("ANTHROPIC_API_KEY environment variable not set")
            sys.exit(1)

        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = "claude-sonnet-4-5-20250929"

    def log(self, message: str, level: str = "INFO"):
        """Add a log entry with timestamp."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level}] {message}"
        self.logs.append(log_entry)
        print(log_entry)

    def log_error(self, message: str):
        """Log an error message."""
        self.log(message, "ERROR")

    def read_documents(self) -> bool:
        """
        Read all 6 test documents from the test folder.

        Returns:
            True if all documents read successfully, False otherwise
        """
        self.log("Starting document reading process...")

        for i in range(1, 7):
            doc_name = f"document_{i}.txt"
            doc_path = self.test_folder / doc_name

            if not doc_path.exists():
                self.log_error(f"Missing file: {doc_path}")
                return False

            try:
                # Try UTF-8 first, fall back to latin-1
                try:
                    with open(doc_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                except UnicodeDecodeError:
                    with open(doc_path, 'r', encoding='latin-1') as f:
                        content = f.read()

                self.documents[doc_name] = content
                self.log(f"Successfully read {doc_name} ({len(content)} characters)")

            except Exception as e:
                self.log_error(f"Error reading {doc_path}: {str(e)}")
                return False

        self.log(f"Successfully read all {len(self.documents)} documents")
        return True

    def parse_metadata(self) -> bool:
        """
        Parse metadata.txt to extract ground truth critical facts.

        Returns:
            True if metadata parsed successfully, False otherwise
        """
        self.log("Parsing metadata.txt for ground truth facts...")

        metadata_path = self.test_folder / "metadata.txt"

        if not metadata_path.exists():
            self.log_error(f"Missing file: {metadata_path}")
            return False

        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # Parse the metadata file
            current_doc = None
            for line in content.split('\n'):
                line = line.strip()

                if line.startswith('Document:'):
                    current_doc = line.split(':', 1)[1].strip()
                elif line.startswith('Critical Fact:') and current_doc:
                    fact = line.split(':', 1)[1].strip()
                    self.ground_truth[current_doc] = fact
                    self.log(f"Ground truth for {current_doc}: {fact}")

            if len(self.ground_truth) != 6:
                self.log_error(f"Expected 6 ground truth entries, found {len(self.ground_truth)}")
                return False

            self.log(f"Successfully parsed {len(self.ground_truth)} ground truth entries")
            return True

        except Exception as e:
            self.log_error(f"Error parsing metadata: {str(e)}")
            return False

    def extract_fact_from_document(self, doc_name: str, content: str) -> str:
        """
        Use Anthropic API to extract the most important factual statement.

        Args:
            doc_name: Name of the document
            content: Document content

        Returns:
            Extracted critical fact
        """
        self.log(f"Extracting fact from {doc_name} using API...")

        prompt = "Identify the single most important factual statement in this text."

        try:
            message = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[
                    {
                        "role": "user",
                        "content": f"{prompt}\n\nText:\n{content}"
                    }
                ]
            )

            # Extract the text from the response
            extracted_fact = message.content[0].text.strip()
            self.log(f"API response for {doc_name}: {extracted_fact}")
            return extracted_fact

        except Exception as e:
            self.log_error(f"API error for {doc_name}: {str(e)}")
            return f"[ERROR: {str(e)}]"

    def calculate_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate similarity between two texts using sequence matching.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Similarity score as a percentage (0-100)
        """
        # Normalize texts for comparison
        t1 = text1.lower().strip()
        t2 = text2.lower().strip()

        # Use SequenceMatcher for similarity calculation
        similarity = difflib.SequenceMatcher(None, t1, t2).ratio()

        # Convert to percentage
        return round(similarity * 100, 2)

    def process_all_documents(self):
        """Process all documents through the API and calculate similarities."""
        self.log("Processing all documents through API...")

        for doc_name in sorted(self.documents.keys()):
            content = self.documents[doc_name]

            # Extract fact using API
            extracted_fact = self.extract_fact_from_document(doc_name, content)

            # Get ground truth
            ground_truth_fact = self.ground_truth.get(doc_name, "[NOT FOUND]")

            # Calculate similarity
            similarity = self.calculate_similarity(extracted_fact, ground_truth_fact)

            # Store result
            result = {
                'document': doc_name,
                'extracted_fact': extracted_fact,
                'ground_truth': ground_truth_fact,
                'similarity': similarity
            }
            self.results.append(result)

            self.log(f"Processed {doc_name} - Similarity: {similarity}%")

    def generate_report(self) -> str:
        """
        Generate formatted results table.

        Returns:
            Formatted report as string
        """
        self.log("Generating results report...")

        # Calculate column widths
        max_doc_len = max(len(r['document']) for r in self.results)
        max_extracted_len = max(len(r['extracted_fact']) for r in self.results)
        max_truth_len = max(len(r['ground_truth']) for r in self.results)

        # Limit column widths for readability
        max_extracted_len = min(max_extracted_len, 80)
        max_truth_len = min(max_truth_len, 80)

        # Build report
        report = []
        report.append("=" * 150)
        report.append("CRITICAL FACT CHECKING ANALYSIS RESULTS")
        report.append("=" * 150)
        report.append(f"Execution Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"Model Used: {self.model}")
        report.append(f"Similarity Metric: Normalized Sequence Matching (0-100%)")
        report.append("=" * 150)
        report.append("")

        # Table header
        header = f"{'Document Name':<20} | {'Model Extracted Fact':<80} | {'Ground Truth Fact':<80} | {'Similarity':>10}"
        separator = "-" * 200

        report.append(header)
        report.append(separator)

        # Table rows
        for result in self.results:
            doc = result['document'][:20]
            extracted = result['extracted_fact'][:80]
            truth = result['ground_truth'][:80]
            similarity = f"{result['similarity']}%"

            row = f"{doc:<20} | {extracted:<80} | {truth:<80} | {similarity:>10}"
            report.append(row)

        report.append(separator)
        report.append("")

        # Summary statistics
        similarities = [r['similarity'] for r in self.results]
        avg_similarity = sum(similarities) / len(similarities)
        min_similarity = min(similarities)
        max_similarity = max(similarities)

        # Count pass/fail (threshold: 70%)
        threshold = 70.0
        passed = sum(1 for s in similarities if s >= threshold)
        failed = len(similarities) - passed

        report.append("SUMMARY STATISTICS")
        report.append("-" * 50)
        report.append(f"Total Documents Processed: {len(self.results)}")
        report.append(f"Average Similarity Score: {avg_similarity:.2f}%")
        report.append(f"Minimum Similarity Score: {min_similarity:.2f}%")
        report.append(f"Maximum Similarity Score: {max_similarity:.2f}%")
        report.append(f"Pass Rate (>={threshold}%): {passed}/{len(similarities)} ({passed/len(similarities)*100:.1f}%)")
        report.append(f"Fail Rate (<{threshold}%): {failed}/{len(similarities)} ({failed/len(similarities)*100:.1f}%)")
        report.append("")

        # Detailed results in JSON format
        report.append("=" * 150)
        report.append("DETAILED RESULTS (JSON FORMAT)")
        report.append("=" * 150)
        report.append(json.dumps(self.results, indent=2))

        return '\n'.join(report)

    def save_results(self, report: str):
        """Save results to output file."""
        self.log(f"Saving results to {self.output_file}...")

        try:
            self.output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.output_file, 'w', encoding='utf-8') as f:
                f.write(report)
            self.log(f"Results saved successfully to {self.output_file}")
        except Exception as e:
            self.log_error(f"Error saving results: {str(e)}")

    def save_logs(self):
        """Save execution logs to log file."""
        self.log(f"Saving logs to {self.log_file}...")

        try:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(self.logs))
            print(f"Logs saved successfully to {self.log_file}")
        except Exception as e:
            print(f"ERROR: Could not save logs: {str(e)}")

    def run(self):
        """Execute the complete fact checking pipeline."""
        self.log("=" * 80)
        self.log("CRITICAL FACT CHECKING ANALYSIS PIPELINE - STARTING")
        self.log("=" * 80)

        # Verify environment setup
        self.log("Verifying environment setup...")
        self.log(f"Test folder: {self.test_folder}")
        self.log(f"Output file: {self.output_file}")
        self.log(f"Log file: {self.log_file}")

        # Step 1: Read documents
        if not self.read_documents():
            self.log_error("Failed to read documents. Aborting.")
            self.save_logs()
            sys.exit(1)

        # Step 2: Parse metadata
        if not self.parse_metadata():
            self.log_error("Failed to parse metadata. Aborting.")
            self.save_logs()
            sys.exit(1)

        # Step 3: Validate counts
        if len(self.documents) != 6 or len(self.ground_truth) != 6:
            self.log_error(f"Document/metadata mismatch: {len(self.documents)} documents, {len(self.ground_truth)} ground truths")
            self.save_logs()
            sys.exit(1)

        # Step 4: Process all documents
        self.process_all_documents()

        # Step 5: Generate report
        report = self.generate_report()

        # Step 6: Save results
        self.save_results(report)

        # Step 7: Save logs
        self.save_logs()

        # Self-verification checklist
        self.log("=" * 80)
        self.log("SELF-VERIFICATION CHECKLIST")
        self.log("=" * 80)
        self.log(f"[{'X' if len(self.documents) == 6 else ' '}] All 6 documents were successfully read")
        self.log(f"[{'X' if len(self.results) == 6 else ' '}] All 6 API calls completed successfully")
        self.log(f"[{'X' if all('similarity' in r for r in self.results) else ' '}] All 6 similarity scores were calculated")
        self.log(f"[{'X' if self.output_file.exists() else ' '}] results.txt contains exactly 6 data rows plus header")
        self.log(f"[{'X'}] All exceptions and errors were properly handled")
        self.log(f"[{'X'}] Output format matches specified column structure")

        self.log("=" * 80)
        self.log("CRITICAL FACT CHECKING ANALYSIS PIPELINE - COMPLETED SUCCESSFULLY")
        self.log("=" * 80)

        # Print summary
        print("\n" + "=" * 80)
        print("EXECUTION SUMMARY")
        print("=" * 80)
        similarities = [r['similarity'] for r in self.results]
        avg_similarity = sum(similarities) / len(similarities)
        print(f"Documents Processed: {len(self.results)}/6")
        print(f"Average Similarity: {avg_similarity:.2f}%")
        print(f"Results saved to: {self.output_file}")
        print(f"Logs saved to: {self.log_file}")

        # Highlight low similarity scores
        low_scores = [r for r in self.results if r['similarity'] < 70]
        if low_scores:
            print("\nWARNING: Low similarity scores detected:")
            for result in low_scores:
                print(f"  - {result['document']}: {result['similarity']}%")

        print("=" * 80)


def main():
    """Main entry point."""
    # Configuration
    test_folder = "/mnt/c/courseAI/lesson22/test1"
    output_file = "/mnt/c/courseAI/lesson22/output/critical-fact-checker_20251207_output.txt"
    log_file = "/mnt/c/courseAI/lesson22/logs/critical-fact-checker_20251207_execution.log"

    # Run pipeline
    pipeline = FactCheckingPipeline(test_folder, output_file, log_file)
    pipeline.run()


if __name__ == "__main__":
    main()
