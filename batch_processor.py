"""
Batch Document Processor for LLM-powered Critical Fact Extraction

This module processes documents through an Anthropic LLM in batches to identify
critical facts, evaluate accuracy against ground truth, and generate comprehensive
performance metrics.
"""

import os
import csv
import time
import logging
from typing import List, Dict, Tuple, Optional
from pathlib import Path
from dataclasses import dataclass, field
import re
from difflib import SequenceMatcher
import anthropic
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend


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


@dataclass
class BatchConfig:
    """Configuration for batch processing"""
    batch_ranges: List[Tuple[int, int]] = field(default_factory=lambda: [
        (1, 2),      # Batch 1: Documents 1-2
        (3, 17),     # Batch 2: Documents 3-17
        (18, 37),    # Batch 3: Documents 18-37
        (38, 87)     # Batch 4: Documents 38-87
    ])


class BatchDocumentProcessor:
    """Main processor for batch document processing with LLM fact extraction"""

    def __init__(
        self,
        documents_folder: str,
        metadata_file: str,
        api_key: Optional[str] = None,
        output_dir: str = "output",
        log_dir: str = "logs"
    ):
        """
        Initialize the batch document processor

        Args:
            documents_folder: Path to folder containing text documents
            metadata_file: Path to CSV file with ground truth facts
            api_key: Anthropic API key (reads from env if not provided)
            output_dir: Directory for output files
            log_dir: Directory for log files
        """
        self.documents_folder = Path(documents_folder)
        self.metadata_file = Path(metadata_file)
        self.output_dir = Path(output_dir)
        self.log_dir = Path(log_dir)

        # Get API key from environment or parameter
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")

        # Initialize Anthropic client
        # If no API key is provided, anthropic library will use default credentials
        try:
            if self.api_key:
                self.client = anthropic.Anthropic(api_key=self.api_key)
            else:
                # Try to initialize without explicit key (uses default auth)
                self.client = anthropic.Anthropic()
        except Exception as e:
            raise ValueError(
                f"Failed to initialize Anthropic client: {e}\n"
                "ANTHROPIC_API_KEY must be provided or set in environment"
            )

        # Setup logging
        self._setup_logging()

        # Load metadata
        self.metadata = self._load_metadata()

        # Processing state
        self.results: List[DocumentResult] = []
        self.batch_config = BatchConfig()

    def _setup_logging(self):
        """Configure logging for the processor"""
        log_file = self.log_dir / f"batch-document-processor_20251207_execution.log"

        # Create logger
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)

        # Remove existing handlers
        self.logger.handlers.clear()

        # File handler
        file_handler = logging.FileHandler(log_file, mode='w', encoding='utf-8')
        file_handler.setLevel(logging.INFO)

        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)

        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)

        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)

        self.logger.info("=" * 80)
        self.logger.info("Batch Document Processor Initialized")
        self.logger.info("=" * 80)

    def _load_metadata(self) -> Dict[str, str]:
        """
        Load ground truth critical facts from metadata CSV

        Returns:
            Dictionary mapping filename to critical fact
        """
        self.logger.info(f"Loading metadata from: {self.metadata_file}")

        if not self.metadata_file.exists():
            raise FileNotFoundError(f"Metadata file not found: {self.metadata_file}")

        metadata = {}
        with open(self.metadata_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                filename = row['filename']
                critical_fact = row['critical_fact']
                metadata[filename] = critical_fact

        self.logger.info(f"Loaded metadata for {len(metadata)} documents")

        # Validate we have all 87 documents
        if len(metadata) != 87:
            self.logger.warning(
                f"Expected 87 documents in metadata, found {len(metadata)}"
            )

        return metadata

    def _get_document_list(self) -> List[str]:
        """
        Get sorted list of document filenames

        Returns:
            Sorted list of document filenames
        """
        # Get all .txt files
        txt_files = list(self.documents_folder.glob("doc_*.txt"))

        # Sort by document number
        def extract_number(path: Path) -> int:
            match = re.search(r'doc_(\d+)\.txt', path.name)
            return int(match.group(1)) if match else 0

        txt_files.sort(key=extract_number)

        filenames = [f.name for f in txt_files]

        self.logger.info(f"Found {len(filenames)} documents to process")

        if len(filenames) != 87:
            self.logger.warning(
                f"Expected 87 documents, found {len(filenames)}"
            )

        return filenames

    def _load_document(self, filename: str) -> str:
        """
        Load content of a document

        Args:
            filename: Name of the document file

        Returns:
            Document content as string
        """
        filepath = self.documents_folder / filename

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            return content
        except UnicodeDecodeError:
            # Fallback to latin-1 encoding
            with open(filepath, 'r', encoding='latin-1') as f:
                content = f.read()
            return content

    def _extract_fact_with_llm(self, document_content: str) -> Tuple[str, int, int, float]:
        """
        Extract critical fact from document using Anthropic LLM

        Args:
            document_content: Full text of the document

        Returns:
            Tuple of (extracted_fact, prompt_tokens, completion_tokens, processing_time_ms)
        """
        prompt = """You are a critical fact extraction expert. Your task is to identify the SINGLE most critical fact in the provided document.

Instructions:
1. Read the entire document carefully
2. Identify the ONE most important, factual statement
3. Return ONLY the exact sentence containing that critical fact
4. Do NOT return any explanation, commentary, or additional text
5. Prioritize factual, verifiable information over opinions or general statements
6. The fact should be the most specific and concrete piece of information

Document:
{document}

Critical Fact (exact sentence only):"""

        start_time = time.perf_counter()

        try:
            # Call Anthropic API with retry logic
            max_retries = 3
            retry_delay = 1.0

            for attempt in range(max_retries):
                try:
                    response = self.client.messages.create(
                        model="claude-sonnet-4-5-20250929",
                        max_tokens=200,
                        temperature=0.0,  # Deterministic extraction
                        messages=[
                            {
                                "role": "user",
                                "content": prompt.format(document=document_content)
                            }
                        ]
                    )
                    break
                except anthropic.RateLimitError as e:
                    if attempt < max_retries - 1:
                        self.logger.warning(
                            f"Rate limit hit, retrying in {retry_delay}s... (attempt {attempt + 1}/{max_retries})"
                        )
                        time.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                    else:
                        raise
                except Exception as e:
                    if attempt < max_retries - 1:
                        self.logger.warning(
                            f"API error: {e}, retrying in {retry_delay}s... (attempt {attempt + 1}/{max_retries})"
                        )
                        time.sleep(retry_delay)
                        retry_delay *= 2
                    else:
                        raise

            end_time = time.perf_counter()
            processing_time_ms = (end_time - start_time) * 1000

            # Extract fact from response
            extracted_fact = response.content[0].text.strip()

            # Get token usage
            prompt_tokens = response.usage.input_tokens
            completion_tokens = response.usage.output_tokens

            return extracted_fact, prompt_tokens, completion_tokens, processing_time_ms

        except Exception as e:
            self.logger.error(f"Failed to extract fact: {e}")
            raise

    def _calculate_accuracy(self, extracted: str, ground_truth: str) -> bool:
        """
        Calculate if extracted fact matches ground truth

        Uses fuzzy string matching and semantic comparison

        Args:
            extracted: Fact extracted by LLM
            ground_truth: Expected fact from metadata

        Returns:
            True if accurate, False otherwise
        """
        # Normalize strings for comparison
        def normalize(text: str) -> str:
            # Convert to lowercase, remove extra whitespace
            text = text.lower().strip()
            # Remove punctuation variations
            text = re.sub(r'\s+', ' ', text)
            return text

        extracted_norm = normalize(extracted)
        ground_truth_norm = normalize(ground_truth)

        # Exact match
        if extracted_norm == ground_truth_norm:
            return True

        # Check if ground truth is contained in extracted
        if ground_truth_norm in extracted_norm:
            return True

        # Check if extracted is contained in ground truth
        if extracted_norm in ground_truth_norm:
            return True

        # Fuzzy matching with high threshold
        similarity = SequenceMatcher(None, extracted_norm, ground_truth_norm).ratio()
        if similarity >= 0.85:  # 85% similarity threshold
            return True

        # Check for key phrase matching
        # Extract key numbers and terms
        def extract_key_terms(text: str) -> set:
            # Extract numbers (including those with commas)
            numbers = set(re.findall(r'\d+(?:,\d+)*(?:\.\d+)?', text))
            # Extract important words (longer than 3 chars, not common words)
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
            if overlap >= 0.75:  # 75% of key terms match
                return True

        return False

    def _process_batch(
        self,
        batch_num: int,
        filenames: List[str],
        cumulative_tokens_global: int
    ) -> int:
        """
        Process a single batch of documents

        Args:
            batch_num: Batch number (1-4)
            filenames: List of filenames in this batch
            cumulative_tokens_global: Running total of tokens across all batches

        Returns:
            Updated cumulative_tokens_global
        """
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

            # Extract fact with LLM
            extracted_fact, prompt_tokens, completion_tokens, processing_time_ms = \
                self._extract_fact_with_llm(document_content)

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
            self.logger.info(f"  Extracted: {extracted_fact[:100]}...")
            self.logger.info(f"  Expected:  {ground_truth_fact[:100]}...")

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

            # Write header
            writer.writerow([
                'filename',
                'batch',
                'processing_time_ms',
                'prompt_tokens',
                'completion_tokens',
                'total_tokens',
                'cumulative_tokens_batch',
                'cumulative_tokens_global',
                'extracted_fact',
                'ground_truth_fact',
                'accurate'
            ])

            # Write data rows (already sorted by filename)
            for result in self.results:
                writer.writerow([
                    result.filename,
                    result.batch,
                    result.processing_time_ms,
                    result.prompt_tokens,
                    result.completion_tokens,
                    result.total_tokens,
                    result.cumulative_tokens_batch,
                    result.cumulative_tokens_global,
                    result.extracted_fact,
                    result.ground_truth_fact,
                    result.accurate
                ])

        self.logger.info(f"Results saved successfully: {output_file}")

    def _generate_graph(self):
        """Generate processing time visualization"""
        output_file = self.output_dir / "processing_time_graph.png"

        self.logger.info(f"Generating graph: {output_file}")

        # Extract data
        filenames = [r.filename for r in self.results]
        processing_times = [r.processing_time_ms for r in self.results]
        batches = [r.batch for r in self.results]
        accuracies = [r.accurate for r in self.results]

        # Extract document numbers for x-axis
        doc_numbers = []
        for filename in filenames:
            match = re.search(r'doc_(\d+)\.txt', filename)
            if match:
                doc_numbers.append(int(match.group(1)))
            else:
                doc_numbers.append(0)

        # Create figure
        fig, ax = plt.subplots(figsize=(16, 8))

        # Color by batch
        batch_colors = {1: '#FF6B6B', 2: '#4ECDC4', 3: '#45B7D1', 4: '#FFA07A'}
        colors = [batch_colors[b] for b in batches]

        # Plot with markers colored by accuracy
        for i, (doc_num, time_ms, batch, acc) in enumerate(zip(doc_numbers, processing_times, batches, accuracies)):
            marker = 'o' if acc == 'Correct' else 'x'
            markersize = 6 if acc == 'Correct' else 8
            ax.scatter(doc_num, time_ms, c=[colors[i]], marker=marker, s=markersize**2, alpha=0.7)

        # Connect with line
        ax.plot(doc_numbers, processing_times, color='gray', alpha=0.3, linewidth=1)

        # Labels and title
        ax.set_xlabel('Document Number', fontsize=12, fontweight='bold')
        ax.set_ylabel('Processing Time (ms)', fontsize=12, fontweight='bold')
        ax.set_title('Document Processing Time by Document Number', fontsize=14, fontweight='bold', pad=20)

        # Grid
        ax.grid(True, alpha=0.3, linestyle='--')

        # Legend for batches
        from matplotlib.patches import Patch
        legend_elements = [
            Patch(facecolor=batch_colors[1], label='Batch 1 (docs 1-2)'),
            Patch(facecolor=batch_colors[2], label='Batch 2 (docs 3-17)'),
            Patch(facecolor=batch_colors[3], label='Batch 3 (docs 18-37)'),
            Patch(facecolor=batch_colors[4], label='Batch 4 (docs 38-87)'),
        ]
        ax.legend(handles=legend_elements, loc='upper right', fontsize=10)

        # Add accuracy markers legend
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

        self.logger.info(f"Graph saved successfully: {output_file}")

    def _generate_output_summary(self):
        """Generate comprehensive output summary file"""
        output_file = self.output_dir / "batch-document-processor_20251207_output.txt"

        self.logger.info(f"Generating output summary: {output_file}")

        # Calculate statistics
        total_docs = len(self.results)
        total_correct = sum(1 for r in self.results if r.accurate == "Correct")
        total_incorrect = total_docs - total_correct
        overall_accuracy = (total_correct / total_docs * 100) if total_docs > 0 else 0

        total_tokens = sum(r.total_tokens for r in self.results)
        total_time_ms = sum(r.processing_time_ms for r in self.results)
        avg_time_ms = total_time_ms / total_docs if total_docs > 0 else 0

        # Batch statistics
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

        # Write summary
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
            f.write(f"4. Execution Log: {self.log_dir / 'batch-document-processor_20251207_execution.log'}\n")
            f.write("=" * 80 + "\n")

        self.logger.info(f"Output summary saved: {output_file}")

    def run(self):
        """Execute the complete batch processing pipeline"""
        self.logger.info("Starting batch document processing pipeline")

        # Get sorted document list
        all_filenames = self._get_document_list()

        if len(all_filenames) != 87:
            self.logger.error(f"Expected 87 documents, found {len(all_filenames)}")
            raise ValueError(f"Document count mismatch: expected 87, found {len(all_filenames)}")

        # Validate metadata coverage
        missing_metadata = []
        for filename in all_filenames:
            if filename not in self.metadata:
                missing_metadata.append(filename)

        if missing_metadata:
            self.logger.error(f"Missing metadata for {len(missing_metadata)} documents: {missing_metadata}")
            raise ValueError(f"Missing metadata for documents: {missing_metadata}")

        # Process batches
        cumulative_tokens_global = 0

        for batch_num, (start, end) in enumerate(self.batch_config.batch_ranges, 1):
            # Get filenames for this batch
            batch_filenames = all_filenames[start-1:end]  # Convert to 0-indexed

            # Process batch
            cumulative_tokens_global = self._process_batch(
                batch_num,
                batch_filenames,
                cumulative_tokens_global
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
        self.logger.info(f"Total Tokens: {cumulative_tokens_global:,}")
        self.logger.info("=" * 80)

        return self.results


if __name__ == "__main__":
    # Example usage
    processor = BatchDocumentProcessor(
        documents_folder="test2",
        metadata_file="test2/metadata.csv",
        output_dir="output",
        log_dir="logs"
    )
    processor.run()
