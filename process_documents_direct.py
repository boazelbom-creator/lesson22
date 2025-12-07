"""
Direct Document Processing Script

This script processes documents and stores requests/responses in a format
that can be batched through Claude Code's API access.
"""

import csv
import json
from pathlib import Path
import re

def prepare_batch_requests():
    """Prepare all document processing requests"""

    base_dir = Path("/mnt/c/courseAI/lesson22")
    docs_dir = base_dir / "test2"
    metadata_file = docs_dir / "metadata.csv"
    output_dir = base_dir / "output"

    # Load metadata
    metadata = {}
    with open(metadata_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            metadata[row['filename']] = row['critical_fact']

    # Get sorted document list
    txt_files = list(docs_dir.glob("doc_*.txt"))

    def extract_number(path):
        match = re.search(r'doc_(\d+)\.txt', path.name)
        return int(match.group(1)) if match else 0

    txt_files.sort(key=extract_number)

    # Prepare batch requests
    requests = []
    batch_ranges = [(1, 2), (3, 17), (18, 37), (38, 87)]

    for batch_num, (start, end) in enumerate(batch_ranges, 1):
        batch_files = txt_files[start-1:end]

        for doc_file in batch_files:
            with open(doc_file, 'r', encoding='utf-8') as f:
                content = f.read()

            requests.append({
                'filename': doc_file.name,
                'batch': batch_num,
                'content': content,
                'ground_truth': metadata.get(doc_file.name, "")
            })

    # Save requests
    requests_file = output_dir / "batch_requests.json"
    with open(requests_file, 'w', encoding='utf-8') as f:
        json.dump(requests, f, indent=2)

    print(f"Prepared {len(requests)} requests")
    print(f"Saved to: {requests_file}")
    return requests_file

if __name__ == "__main__":
    prepare_batch_requests()
