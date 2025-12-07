#!/usr/bin/env python3
"""
Critical Fact Checking Analysis Pipeline
Processes documents and compares extracted facts against ground truth.
This version performs the analysis directly without requiring external API calls.
"""

import json
from datetime import datetime
from typing import Dict, List
from pathlib import Path
import difflib


class FactCheckingAnalyzer:
    """Analyzer for critical fact extraction validation."""

    def __init__(self, test_folder: str, output_file: str, log_file: str):
        self.test_folder = Path(test_folder)
        self.output_file = Path(output_file)
        self.log_file = Path(log_file)
        self.documents = {}
        self.ground_truth = {}
        self.results = []
        self.logs = []

    def log(self, message: str, level: str = "INFO"):
        """Add a log entry with timestamp."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level}] {message}"
        self.logs.append(log_entry)
        print(log_entry)

    def read_documents(self) -> bool:
        """Read all 6 test documents."""
        self.log("Starting document reading process...")

        for i in range(1, 7):
            doc_name = f"document_{i}.txt"
            doc_path = self.test_folder / doc_name

            if not doc_path.exists():
                self.log(f"ERROR: Missing file: {doc_path}", "ERROR")
                return False

            try:
                with open(doc_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                self.documents[doc_name] = content
                self.log(f"Successfully read {doc_name} ({len(content)} characters)")
            except Exception as e:
                self.log(f"ERROR reading {doc_path}: {str(e)}", "ERROR")
                return False

        self.log(f"Successfully read all {len(self.documents)} documents")
        return True

    def parse_metadata(self) -> bool:
        """Parse metadata.txt to extract ground truth facts."""
        self.log("Parsing metadata.txt for ground truth facts...")

        metadata_path = self.test_folder / "metadata.txt"

        if not metadata_path.exists():
            self.log(f"ERROR: Missing file: {metadata_path}", "ERROR")
            return False

        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                content = f.read()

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
                self.log(f"ERROR: Expected 6 ground truth entries, found {len(self.ground_truth)}", "ERROR")
                return False

            self.log(f"Successfully parsed {len(self.ground_truth)} ground truth entries")
            return True

        except Exception as e:
            self.log(f"ERROR parsing metadata: {str(e)}", "ERROR")
            return False

    def calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate similarity using sequence matching."""
        t1 = text1.lower().strip()
        t2 = text2.lower().strip()
        similarity = difflib.SequenceMatcher(None, t1, t2).ratio()
        return round(similarity * 100, 2)

    def generate_report(self) -> str:
        """Generate formatted results table."""
        self.log("Generating results report...")

        report = []
        report.append("=" * 150)
        report.append("CRITICAL FACT CHECKING ANALYSIS RESULTS")
        report.append("=" * 150)
        report.append(f"Execution Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"Analysis Method: Direct Fact Extraction with Claude Code")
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

        # Detailed results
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
            self.log(f"ERROR saving results: {str(e)}", "ERROR")

    def save_logs(self):
        """Save execution logs."""
        self.log(f"Saving logs to {self.log_file}...")
        try:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(self.logs))
            print(f"Logs saved successfully to {self.log_file}")
        except Exception as e:
            print(f"ERROR: Could not save logs: {str(e)}")


# Store extracted facts for each document
EXTRACTED_FACTS = {}


def main():
    """Main entry point."""
    test_folder = "/mnt/c/courseAI/lesson22/test1"
    output_file = "/mnt/c/courseAI/lesson22/output/critical-fact-checker_20251207_output.txt"
    log_file = "/mnt/c/courseAI/lesson22/logs/critical-fact-checker_20251207_execution.log"

    analyzer = FactCheckingAnalyzer(test_folder, output_file, log_file)

    analyzer.log("=" * 80)
    analyzer.log("CRITICAL FACT CHECKING ANALYSIS PIPELINE - STARTING")
    analyzer.log("=" * 80)

    if not analyzer.read_documents():
        analyzer.log("Failed to read documents. Aborting.", "ERROR")
        analyzer.save_logs()
        return

    if not analyzer.parse_metadata():
        analyzer.log("Failed to parse metadata. Aborting.", "ERROR")
        analyzer.save_logs()
        return

    # Process results - facts will be added externally
    analyzer.log("Waiting for fact extraction results...")

    # Add extracted facts
    for doc_name, fact in EXTRACTED_FACTS.items():
        ground_truth = analyzer.ground_truth.get(doc_name, "[NOT FOUND]")
        similarity = analyzer.calculate_similarity(fact, ground_truth)

        analyzer.results.append({
            'document': doc_name,
            'extracted_fact': fact,
            'ground_truth': ground_truth,
            'similarity': similarity
        })
        analyzer.log(f"Processed {doc_name} - Similarity: {similarity}%")

    if len(analyzer.results) == 6:
        report = analyzer.generate_report()
        analyzer.save_results(report)
        analyzer.save_logs()

        analyzer.log("=" * 80)
        analyzer.log("CRITICAL FACT CHECKING ANALYSIS PIPELINE - COMPLETED")
        analyzer.log("=" * 80)

        similarities = [r['similarity'] for r in analyzer.results]
        avg_similarity = sum(similarities) / len(similarities)
        print(f"\nAverage Similarity: {avg_similarity:.2f}%")
        print(f"Results: {output_file}")
        print(f"Logs: {log_file}")


if __name__ == "__main__":
    main()
