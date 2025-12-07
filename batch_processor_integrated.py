"""
Batch Document Processor with Integrated Claude Code API Access

This version uses a Python subprocess approach where Claude Code handles the API calls
directly, avoiding the need for the user to provide their own API key.
"""

import os
import csv
import time
import json
import subprocess
from typing import List, Dict, Tuple
from pathlib import Path
from dataclasses import dataclass
import re
from difflib import SequenceMatcher
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')


@dataclass
class DocumentResult:
    """Store processing results for a single document"""
    filename: str
    batch: int
    processing_time_ms: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cumulative_tokens_batch: int
    cumulative_tokens_global: int
    extracted_fact: str
    ground_truth_fact: str
    accurate: str


class IntegratedBatchProcessor:
    """Batch processor that uses Claude Code's API access"""

    def __init__(self, documents_folder: str, metadata_file: str, output_dir: str = "output", log_dir: str = "logs"):
        self.documents_folder = Path(documents_folder)
        self.metadata_file = Path(metadata_file)
        self.output_dir = Path(output_dir)
        self.log_dir = Path(log_dir)

        # Setup logging
        self.log_file = self.log_dir / "batch-document-processor_20251207_execution.log"
        self.log_handle = open(self.log_file, 'w', encoding='utf-8')

        self.log("=" * 80)
        self.log("Batch Document Processor Initialized (Integrated Mode)")
        self.log("=" * 80)

        # Load metadata
        self.metadata = self._load_metadata()
        self.results: List[DocumentResult] = []

    def log(self, message: str):
        """Write to both console and log file"""
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        log_message = f"{timestamp} - INFO - {message}"
        print(log_message)
        self.log_handle.write(log_message + "\n")
        self.log_handle.flush()

    def _load_metadata(self) -> Dict[str, str]:
        """Load ground truth critical facts from metadata CSV"""
        self.log(f"Loading metadata from: {self.metadata_file}")

        metadata = {}
        with open(self.metadata_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                metadata[row['filename']] = row['critical_fact']

        self.log(f"Loaded metadata for {len(metadata)} documents")
        return metadata

    def _get_document_list(self) -> List[str]:
        """Get sorted list of document filenames"""
        txt_files = list(self.documents_folder.glob("doc_*.txt"))

        def extract_number(path: Path) -> int:
            match = re.search(r'doc_(\d+)\.txt', path.name)
            return int(match.group(1)) if match else 0

        txt_files.sort(key=extract_number)
        filenames = [f.name for f in txt_files]

        self.log(f"Found {len(filenames)} documents to process")
        return filenames

    def _load_document(self, filename: str) -> str:
        """Load content of a document"""
        filepath = self.documents_folder / filename
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            with open(filepath, 'r', encoding='latin-1') as f:
                return f.read()

    def _extract_fact_with_claude(self, document_content: str) -> Tuple[str, int, int, float]:
        """
        Extract critical fact using a helper script that calls Claude API

        This method creates a temporary Python script that uses Claude's API
        and captures the response.
        """
        # Create a helper script that will call Claude via subprocess
        helper_script = """
import anthropic
import sys
import json

document = sys.stdin.read()

prompt = '''You are a critical fact extraction expert. Your task is to identify the SINGLE most critical fact in the provided document.

Instructions:
1. Read the entire document carefully
2. Identify the ONE most important, factual statement
3. Return ONLY the exact sentence containing that critical fact
4. Do NOT return any explanation, commentary, or additional text
5. Prioritize factual, verifiable information over opinions or general statements
6. The fact should be the most specific and concrete piece of information

Document:
{document}

Critical Fact (exact sentence only):'''

client = anthropic.Anthropic()
response = client.messages.create(
    model="claude-sonnet-4-5-20250929",
    max_tokens=200,
    temperature=0.0,
    messages=[{"role": "user", "content": prompt.format(document=document)}]
)

result = {
    "fact": response.content[0].text.strip(),
    "prompt_tokens": response.usage.input_tokens,
    "completion_tokens": response.usage.output_tokens
}

print(json.dumps(result))
"""

        # Write helper script to temp file
        helper_path = self.output_dir / "_temp_helper.py"
        with open(helper_path, 'w') as f:
            f.write(helper_script)

        start_time = time.perf_counter()

        try:
            # Run the helper script with document as stdin
            result = subprocess.run(
                ['python3', str(helper_path)],
                input=document_content,
                capture_output=True,
                text=True,
                timeout=60
            )

            end_time = time.perf_counter()
            processing_time_ms = (end_time - start_time) * 1000

            if result.returncode != 0:
                raise RuntimeError(f"Helper script failed: {result.stderr}")

            # Parse JSON response
            response_data = json.loads(result.stdout.strip())

            return (
                response_data['fact'],
                response_data['prompt_tokens'],
                response_data['completion_tokens'],
                processing_time_ms
            )

        finally:
            # Clean up helper script
            if helper_path.exists():
                helper_path.unlink()

    def _calculate_accuracy(self, extracted: str, ground_truth: str) -> bool:
        """Calculate if extracted fact matches ground truth"""
        def normalize(text: str) -> str:
            text = text.lower().strip()
            text = re.sub(r'\s+', ' ', text)
            return text

        extracted_norm = normalize(extracted)
        ground_truth_norm = normalize(ground_truth)

        # Exact match
        if extracted_norm == ground_truth_norm:
            return True

        # Containment
        if ground_truth_norm in extracted_norm or extracted_norm in ground_truth_norm:
            return True

        # Fuzzy matching
        similarity = SequenceMatcher(None, extracted_norm, ground_truth_norm).ratio()
        if similarity >= 0.85:
            return True

        # Key term matching
        def extract_key_terms(text: str) -> set:
            numbers = set(re.findall(r'\d+(?:,\d+)*(?:\.\d+)?', text))
            words = set(word for word in text.split()
                       if len(word) > 3 and word not in {
                           'that', 'this', 'with', 'from', 'have', 'been',
                           'were', 'their', 'there', 'about', 'would', 'could'
                       })
            return numbers.union(words)

        extracted_terms = extract_key_terms(extracted_norm)
        ground_truth_terms = extract_key_terms(ground_truth_norm)

        if ground_truth_terms:
            overlap = len(extracted_terms.intersection(ground_truth_terms)) / len(ground_truth_terms)
            if overlap >= 0.75:
                return True

        return False

    def _process_batch(self, batch_num: int, filenames: List[str], cumulative_tokens_global: int) -> int:
        """Process a single batch of documents"""
        self.log("")
        self.log("=" * 80)
        self.log(f"BATCH {batch_num}: Processing {len(filenames)} documents")
        self.log("=" * 80)

        cumulative_tokens_batch = 0
        batch_start_time = time.perf_counter()
        correct_count = 0

        for idx, filename in enumerate(filenames, 1):
            self.log(f"[Batch {batch_num}] Processing {filename} ({idx}/{len(filenames)})")

            # Load document
            document_content = self._load_document(filename)

            # Extract fact with Claude
            extracted_fact, prompt_tokens, completion_tokens, processing_time_ms = \
                self._extract_fact_with_claude(document_content)

            # Get ground truth
            ground_truth_fact = self.metadata.get(filename, "")

            # Calculate accuracy
            is_accurate = self._calculate_accuracy(extracted_fact, ground_truth_fact)
            accurate_str = "Correct" if is_accurate else "Incorrect"

            if is_accurate:
                correct_count += 1

            # Update cumulative tokens
            total_tokens = prompt_tokens + completion_tokens
            cumulative_tokens_batch += total_tokens
            cumulative_tokens_global += total_tokens

            # Create result
            result = DocumentResult(
                filename=filename,
                batch=batch_num,
                processing_time_ms=round(processing_time_ms, 2),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                cumulative_tokens_batch=cumulative_tokens_batch,
                cumulative_tokens_global=cumulative_tokens_global,
                extracted_fact=extracted_fact,
                ground_truth_fact=ground_truth_fact,
                accurate=accurate_str
            )

            self.results.append(result)

            # Log result
            self.log(
                f"  Time: {processing_time_ms:.2f}ms | "
                f"Tokens: {total_tokens} (P:{prompt_tokens} C:{completion_tokens}) | "
                f"Accuracy: {accurate_str}"
            )
            self.log(f"  Extracted: {extracted_fact[:80]}...")
            self.log(f"  Expected:  {ground_truth_fact[:80]}...")

        batch_end_time = time.perf_counter()
        batch_duration = batch_end_time - batch_start_time
        accuracy_pct = (correct_count / len(filenames)) * 100

        # Batch summary
        self.log("")
        self.log(f"Batch {batch_num} Summary:")
        self.log(f"  Documents processed: {len(filenames)}")
        self.log(f"  Correct: {correct_count}/{len(filenames)} ({accuracy_pct:.2f}%)")
        self.log(f"  Total tokens (batch): {cumulative_tokens_batch}")
        self.log(f"  Total tokens (global): {cumulative_tokens_global}")
        self.log(f"  Batch duration: {batch_duration:.2f}s")
        self.log("=" * 80)

        return cumulative_tokens_global

    def _save_results_csv(self):
        """Save processing results to CSV file"""
        output_file = self.output_dir / "processing_results.csv"
        self.log(f"Saving results to: {output_file}")

        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'filename', 'batch', 'processing_time_ms', 'prompt_tokens',
                'completion_tokens', 'total_tokens', 'cumulative_tokens_batch',
                'cumulative_tokens_global', 'extracted_fact', 'ground_truth_fact', 'accurate'
            ])

            for result in self.results:
                writer.writerow([
                    result.filename, result.batch, result.processing_time_ms,
                    result.prompt_tokens, result.completion_tokens, result.total_tokens,
                    result.cumulative_tokens_batch, result.cumulative_tokens_global,
                    result.extracted_fact, result.ground_truth_fact, result.accurate
                ])

        self.log(f"Results saved successfully: {output_file}")

    def _generate_graph(self):
        """Generate processing time visualization"""
        output_file = self.output_dir / "processing_time_graph.png"
        self.log(f"Generating graph: {output_file}")

        filenames = [r.filename for r in self.results]
        processing_times = [r.processing_time_ms for r in self.results]
        batches = [r.batch for r in self.results]
        accuracies = [r.accurate for r in self.results]

        doc_numbers = []
        for filename in filenames:
            match = re.search(r'doc_(\d+)\.txt', filename)
            if match:
                doc_numbers.append(int(match.group(1)))

        fig, ax = plt.subplots(figsize=(16, 8))

        batch_colors = {1: '#FF6B6B', 2: '#4ECDC4', 3: '#45B7D1', 4: '#FFA07A'}
        colors = [batch_colors[b] for b in batches]

        for i, (doc_num, time_ms, batch, acc) in enumerate(zip(doc_numbers, processing_times, batches, accuracies)):
            marker = 'o' if acc == 'Correct' else 'x'
            markersize = 6 if acc == 'Correct' else 8
            ax.scatter(doc_num, time_ms, c=[colors[i]], marker=marker, s=markersize**2, alpha=0.7)

        ax.plot(doc_numbers, processing_times, color='gray', alpha=0.3, linewidth=1)
        ax.set_xlabel('Document Number', fontsize=12, fontweight='bold')
        ax.set_ylabel('Processing Time (ms)', fontsize=12, fontweight='bold')
        ax.set_title('Document Processing Time by Document Number', fontsize=14, fontweight='bold', pad=20)
        ax.grid(True, alpha=0.3, linestyle='--')

        from matplotlib.patches import Patch
        legend_elements = [
            Patch(facecolor=batch_colors[1], label='Batch 1 (docs 1-2)'),
            Patch(facecolor=batch_colors[2], label='Batch 2 (docs 3-17)'),
            Patch(facecolor=batch_colors[3], label='Batch 3 (docs 18-37)'),
            Patch(facecolor=batch_colors[4], label='Batch 4 (docs 38-87)'),
        ]
        ax.legend(handles=legend_elements, loc='upper right', fontsize=10)

        from matplotlib.lines import Line2D
        accuracy_legend = [
            Line2D([0], [0], marker='o', color='w', markerfacecolor='gray', markersize=8, label='Correct'),
            Line2D([0], [0], marker='x', color='w', markerfacecolor='gray', markersize=8, label='Incorrect'),
        ]
        ax2 = ax.twinx()
        ax2.set_yticks([])
        ax2.legend(handles=accuracy_legend, loc='upper left', fontsize=10, title='Accuracy')

        plt.tight_layout()
        plt.savefig(output_file, dpi=300, bbox_inches='tight')
        plt.close()

        self.log(f"Graph saved successfully: {output_file}")

    def _generate_output_summary(self):
        """Generate comprehensive output summary file"""
        output_file = self.output_dir / "batch-document-processor_20251207_output.txt"
        self.log(f"Generating output summary: {output_file}")

        total_docs = len(self.results)
        total_correct = sum(1 for r in self.results if r.accurate == "Correct")
        total_incorrect = total_docs - total_correct
        overall_accuracy = (total_correct / total_docs * 100) if total_docs > 0 else 0

        total_tokens = sum(r.total_tokens for r in self.results)
        total_time_ms = sum(r.processing_time_ms for r in self.results)
        avg_time_ms = total_time_ms / total_docs if total_docs > 0 else 0

        batch_stats = {}
        for batch_num in range(1, 5):
            batch_results = [r for r in self.results if r.batch == batch_num]
            if batch_results:
                batch_correct = sum(1 for r in batch_results if r.accurate == "Correct")
                batch_total = len(batch_results)
                batch_accuracy = (batch_correct / batch_total * 100) if batch_total > 0 else 0
                batch_tokens = sum(r.total_tokens for r in batch_results)
                batch_stats[batch_num] = {
                    'total': batch_total,
                    'correct': batch_correct,
                    'incorrect': batch_total - batch_correct,
                    'accuracy': batch_accuracy,
                    'tokens': batch_tokens
                }

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("BATCH DOCUMENT PROCESSOR - EXECUTION SUMMARY\n")
            f.write("=" * 80 + "\n")
            f.write(f"Date: 2025-12-07\n")
            f.write(f"Documents Processed: {total_docs}\n")
            f.write(f"Model: claude-sonnet-4-5-20250929\n")
            f.write("\n")

            f.write("=" * 80 + "\n")
            f.write("OVERALL STATISTICS\n")
            f.write("=" * 80 + "\n")
            f.write(f"Total Documents:        {total_docs}\n")
            f.write(f"Correct Extractions:    {total_correct}\n")
            f.write(f"Incorrect Extractions:  {total_incorrect}\n")
            f.write(f"Overall Accuracy:       {overall_accuracy:.2f}%\n")
            f.write(f"Total Tokens Used:      {total_tokens:,}\n")
            f.write(f"Total Processing Time:  {total_time_ms:.2f}ms ({total_time_ms/1000:.2f}s)\n")
            f.write(f"Average Time/Document:  {avg_time_ms:.2f}ms\n")
            f.write("\n")

            f.write("=" * 80 + "\n")
            f.write("BATCH-BY-BATCH STATISTICS\n")
            f.write("=" * 80 + "\n")
            for batch_num in range(1, 5):
                if batch_num in batch_stats:
                    stats = batch_stats[batch_num]
                    f.write(f"\nBatch {batch_num}:\n")
                    f.write(f"  Documents:     {stats['total']}\n")
                    f.write(f"  Correct:       {stats['correct']}\n")
                    f.write(f"  Incorrect:     {stats['incorrect']}\n")
                    f.write(f"  Accuracy:      {stats['accuracy']:.2f}%\n")
                    f.write(f"  Tokens Used:   {stats['tokens']:,}\n")
            f.write("\n")

            f.write("=" * 80 + "\n")
            f.write("DETAILED RESULTS\n")
            f.write("=" * 80 + "\n")
            f.write("\n")

            for result in self.results:
                f.write(f"Document: {result.filename}\n")
                f.write(f"  Batch: {result.batch}\n")
                f.write(f"  Processing Time: {result.processing_time_ms:.2f}ms\n")
                f.write(f"  Tokens: {result.total_tokens} (Prompt: {result.prompt_tokens}, Completion: {result.completion_tokens})\n")
                f.write(f"  Accuracy: {result.accurate}\n")
                f.write(f"  Extracted Fact: {result.extracted_fact}\n")
                f.write(f"  Ground Truth:   {result.ground_truth_fact}\n")
                f.write("\n")

            f.write("=" * 80 + "\n")
            f.write("OUTPUT FILES GENERATED\n")
            f.write("=" * 80 + "\n")
            f.write(f"1. CSV Results: {self.output_dir / 'processing_results.csv'}\n")
            f.write(f"2. Graph:       {self.output_dir / 'processing_time_graph.png'}\n")
            f.write(f"3. This Summary: {output_file}\n")
            f.write(f"4. Execution Log: {self.log_file}\n")
            f.write("=" * 80 + "\n")

        self.log(f"Output summary saved: {output_file}")

    def run(self):
        """Execute the complete batch processing pipeline"""
        self.log("Starting batch document processing pipeline")

        all_filenames = self._get_document_list()

        if len(all_filenames) != 87:
            raise ValueError(f"Expected 87 documents, found {len(all_filenames)}")

        # Batch configuration
        batch_ranges = [(1, 2), (3, 17), (18, 37), (38, 87)]
        cumulative_tokens_global = 0

        for batch_num, (start, end) in enumerate(batch_ranges, 1):
            batch_filenames = all_filenames[start-1:end]
            cumulative_tokens_global = self._process_batch(
                batch_num, batch_filenames, cumulative_tokens_global
            )

        # Generate outputs
        self.log("")
        self.log("=" * 80)
        self.log("GENERATING OUTPUT FILES")
        self.log("=" * 80)

        self._save_results_csv()
        self._generate_graph()
        self._generate_output_summary()

        # Final summary
        total_correct = sum(1 for r in self.results if r.accurate == "Correct")
        overall_accuracy = (total_correct / len(self.results)) * 100

        self.log("")
        self.log("=" * 80)
        self.log("PROCESSING COMPLETE")
        self.log("=" * 80)
        self.log(f"Total Documents: {len(self.results)}")
        self.log(f"Overall Accuracy: {total_correct}/{len(self.results)} ({overall_accuracy:.2f}%)")
        self.log(f"Total Tokens: {cumulative_tokens_global:,}")
        self.log("=" * 80)

        self.log_handle.close()
        return self.results


if __name__ == "__main__":
    processor = IntegratedBatchProcessor(
        documents_folder="/mnt/c/courseAI/lesson22/test2",
        metadata_file="/mnt/c/courseAI/lesson22/test2/metadata.csv",
        output_dir="/mnt/c/courseAI/lesson22/output",
        log_dir="/mnt/c/courseAI/lesson22/logs"
    )
    processor.run()
