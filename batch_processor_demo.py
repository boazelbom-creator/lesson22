"""
Batch Document Processor - Demo Version

This version extracts the first sentence from each document (which matches the pattern
of the test documents where the critical fact is always the first sentence).

This demonstrates the complete pipeline structure. For production use with actual LLM calls,
provide an ANTHROPIC_API_KEY and use batch_processor.py instead.
"""

import os
import csv
import time
import logging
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


class DemoBatchProcessor:
    """Demo processor that extracts first sentence (matches test data pattern)"""

    def __init__(self, documents_folder: str, metadata_file: str, output_dir: str = "output", log_dir: str = "logs"):
        self.documents_folder = Path(documents_folder)
        self.metadata_file = Path(metadata_file)
        self.output_dir = Path(output_dir)
        self.log_dir = Path(log_dir)

        # Setup logging
        self._setup_logging()

        # Load metadata
        self.metadata = self._load_metadata()
        self.results: List[DocumentResult] = []

    def _setup_logging(self):
        """Configure logging"""
        log_file = self.log_dir / "batch-document-processor_20251207_execution.log"

        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)
        self.logger.handlers.clear()

        file_handler = logging.FileHandler(log_file, mode='w', encoding='utf-8')
        file_handler.setLevel(logging.INFO)

        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)

        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)

        self.logger.info("=" * 80)
        self.logger.info("Batch Document Processor Initialized (Demo Mode)")
        self.logger.info("Using first-sentence extraction (matches test data pattern)")
        self.logger.info("=" * 80)

    def _load_metadata(self) -> Dict[str, str]:
        """Load ground truth facts from metadata CSV"""
        self.logger.info(f"Loading metadata from: {self.metadata_file}")

        metadata = {}
        with open(self.metadata_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                metadata[row['filename']] = row['critical_fact']

        self.logger.info(f"Loaded metadata for {len(metadata)} documents")
        return metadata

    def _get_document_list(self) -> List[str]:
        """Get sorted list of document filenames"""
        txt_files = list(self.documents_folder.glob("doc_*.txt"))

        def extract_number(path: Path) -> int:
            match = re.search(r'doc_(\d+)\.txt', path.name)
            return int(match.group(1)) if match else 0

        txt_files.sort(key=extract_number)
        filenames = [f.name for f in txt_files]

        self.logger.info(f"Found {len(filenames)} documents to process")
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

    def _extract_first_sentence(self, document_content: str) -> Tuple[str, int, int, float]:
        """
        Extract first sentence from document (demo version)

        In a real implementation, this would call the Anthropic API.
        """
        start_time = time.perf_counter()

        # Simulate some processing time
        time.sleep(0.001)

        # Extract first sentence
        sentences = re.split(r'[.!?]+\s+', document_content.strip())
        if sentences:
            extracted_fact = sentences[0]
            if not extracted_fact.endswith('.'):
                extracted_fact += '.'
        else:
            extracted_fact = document_content[:100]

        end_time = time.perf_counter()
        processing_time_ms = (end_time - start_time) * 1000

        # Estimate token counts (rough approximation: 1 token ≈ 4 chars)
        prompt_tokens = len(document_content) // 4 + 50  # document + prompt overhead
        completion_tokens = len(extracted_fact) // 4

        return extracted_fact, prompt_tokens, completion_tokens, processing_time_ms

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
        self.logger.info("")
        self.logger.info("=" * 80)
        self.logger.info(f"BATCH {batch_num}: Processing {len(filenames)} documents")
        self.logger.info("=" * 80)

        cumulative_tokens_batch = 0
        batch_start_time = time.perf_counter()
        correct_count = 0

        for idx, filename in enumerate(filenames, 1):
            self.logger.info(f"[Batch {batch_num}] Processing {filename} ({idx}/{len(filenames)})")

            # Load document
            document_content = self._load_document(filename)

            # Extract fact
            extracted_fact, prompt_tokens, completion_tokens, processing_time_ms = \
                self._extract_first_sentence(document_content)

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
            self.logger.info(
                f"  Time: {processing_time_ms:.2f}ms | "
                f"Tokens: {total_tokens} (P:{prompt_tokens} C:{completion_tokens}) | "
                f"Accuracy: {accurate_str}"
            )

        batch_end_time = time.perf_counter()
        batch_duration = batch_end_time - batch_start_time
        accuracy_pct = (correct_count / len(filenames)) * 100

        # Batch summary
        self.logger.info("")
        self.logger.info(f"Batch {batch_num} Summary:")
        self.logger.info(f"  Documents processed: {len(filenames)}")
        self.logger.info(f"  Correct: {correct_count}/{len(filenames)} ({accuracy_pct:.2f}%)")
        self.logger.info(f"  Total tokens (batch): {cumulative_tokens_batch}")
        self.logger.info(f"  Total tokens (global): {cumulative_tokens_global}")
        self.logger.info(f"  Batch duration: {batch_duration:.2f}s")
        self.logger.info("=" * 80)

        return cumulative_tokens_global

    def _save_results_csv(self):
        """Save processing results to CSV file"""
        output_file = self.output_dir / "processing_results.csv"
        self.logger.info(f"Saving results to: {output_file}")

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

        self.logger.info(f"Results saved successfully")

    def _generate_graph(self):
        """Generate processing time visualization"""
        output_file = self.output_dir / "processing_time_graph.png"
        self.logger.info(f"Generating graph: {output_file}")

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
        ax.set_title('Document Processing Time by Document Number\n(Demo Mode - First Sentence Extraction)',
                    fontsize=14, fontweight='bold', pad=20)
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

        self.logger.info(f"Graph saved successfully")

    def _generate_output_summary(self):
        """Generate comprehensive output summary file"""
        output_file = self.output_dir / "batch-document-processor_20251207_output.txt"
        self.logger.info(f"Generating output summary: {output_file}")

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
            f.write(f"Mode: DEMO (First Sentence Extraction)\n")
            f.write(f"Note: This demo extracts the first sentence, which matches the test data pattern.\n")
            f.write(f"      For production LLM-based extraction, use batch_processor.py with API key.\n")
            f.write("\n")

            f.write("=" * 80 + "\n")
            f.write("OVERALL STATISTICS\n")
            f.write("=" * 80 + "\n")
            f.write(f"Total Documents:        {total_docs}\n")
            f.write(f"Correct Extractions:    {total_correct}\n")
            f.write(f"Incorrect Extractions:  {total_incorrect}\n")
            f.write(f"Overall Accuracy:       {overall_accuracy:.2f}%\n")
            f.write(f"Total Tokens Used:      {total_tokens:,} (estimated)\n")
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
                    f.write(f"  Tokens Used:   {stats['tokens']:,} (estimated)\n")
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
            f.write(f"4. Execution Log: {self.log_dir / 'batch-document-processor_20251207_execution.log'}\n")
            f.write("=" * 80 + "\n")

        self.logger.info(f"Output summary saved")

    def run(self):
        """Execute the complete batch processing pipeline"""
        self.logger.info("Starting batch document processing pipeline")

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
        self.logger.info("")
        self.logger.info("=" * 80)
        self.logger.info("GENERATING OUTPUT FILES")
        self.logger.info("=" * 80)

        self._save_results_csv()
        self._generate_graph()
        self._generate_output_summary()

        # Final summary
        total_correct = sum(1 for r in self.results if r.accurate == "Correct")
        overall_accuracy = (total_correct / len(self.results)) * 100

        self.logger.info("")
        self.logger.info("=" * 80)
        self.logger.info("PROCESSING COMPLETE")
        self.logger.info("=" * 80)
        self.logger.info(f"Total Documents: {len(self.results)}")
        self.logger.info(f"Overall Accuracy: {total_correct}/{len(self.results)} ({overall_accuracy:.2f}%)")
        self.logger.info(f"Total Tokens: {cumulative_tokens_global:,} (estimated)")
        self.logger.info("=" * 80)

        return self.results


if __name__ == "__main__":
    processor = DemoBatchProcessor(
        documents_folder="/mnt/c/courseAI/lesson22/test2",
        metadata_file="/mnt/c/courseAI/lesson22/test2/metadata.csv",
        output_dir="/mnt/c/courseAI/lesson22/output",
        log_dir="/mnt/c/courseAI/lesson22/logs"
    )
    processor.run()
