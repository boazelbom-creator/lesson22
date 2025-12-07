# Drug Side Effect Finder

A production-ready Python application that searches medical documents for drug side effects related to specific diseases using two distinct approaches:

1. **LLM Full-Scan Mode**: Processes all documents through Claude API in batches
2. **RAG Mode**: Uses ChromaDB for efficient retrieval and Claude for analysis

## Features

- Batch processing for large document collections
- Token usage tracking and cost estimation
- Robust error handling with exponential backoff
- Comprehensive logging and execution tracking
- Both text and JSON output formats
- Persistent vector database for RAG mode

## Installation

### Prerequisites

- Python 3.8 or higher
- pip package manager

### Setup

1. Clone or download this repository

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure API keys:
```bash
cp .env.example .env
# Edit .env and add your API keys
```

Required API keys:
- **ANTHROPIC_API_KEY**: Required for both modes (get from https://console.anthropic.com/)
- **OPENAI_API_KEY**: Required only for RAG mode (get from https://platform.openai.com/)

## Usage

### Basic Commands

**LLM Full-Scan Mode:**
```bash
python main.py --mode llm --disease "influenza" --directory test3
```

**RAG Mode:**
```bash
python main.py --mode rag --disease "diabetes" --directory test3
```

### Command-Line Arguments

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--mode` | Yes | - | Processing mode: `llm` or `rag` |
| `--disease` | Yes | - | Disease name to search for |
| `--directory` | No | `test3` | Directory containing .txt medical documents |
| `--output` | No | Auto-generated | Output file path |
| `--log` | No | Auto-generated | Log file path |
| `--format` | No | `text` | Output format: `text` or `json` |
| `--rebuild-index` | No | False | Rebuild ChromaDB index (RAG mode only) |
| `--verbose` | No | False | Enable debug logging |

### Examples

**Search for cancer-related side effects with custom output:**
```bash
python main.py --mode llm --disease "cancer" --output results/cancer_findings.txt
```

**RAG mode with verbose logging:**
```bash
python main.py --mode rag --disease "hypertension" --verbose
```

**Rebuild RAG index:**
```bash
python main.py --mode rag --disease "diabetes" --rebuild-index
```

**JSON output format:**
```bash
python main.py --mode llm --disease "influenza" --format json --output results.json
```

## How It Works

### LLM Full-Scan Mode

1. **Document Loading**: Reads all .txt files from the specified directory
2. **Batching**: Groups documents to fit within Claude's context window (~90k tokens per batch)
3. **API Processing**: Sends batches to Claude API with specialized prompts
4. **Aggregation**: Combines and deduplicates findings from all batches
5. **Output**: Writes formatted results with source citations

**Advantages:**
- Comprehensive analysis of all documents
- High recall (finds all relevant mentions)
- No preprocessing required

**Trade-offs:**
- Higher token usage and cost
- Longer processing time for large collections

### RAG Mode

1. **Document Chunking**: Splits documents into ~800-token chunks with overlap
2. **Embedding Generation**: Creates vector embeddings using OpenAI's embedding model
3. **Vector Storage**: Stores embeddings in ChromaDB (persistent)
4. **Query Retrieval**: Finds top-K most relevant chunks for the disease query
5. **LLM Analysis**: Sends only relevant chunks to Claude for analysis
6. **Output**: Writes findings with confidence scores

**Advantages:**
- Efficient for large document collections
- Lower token usage and cost
- Faster processing after initial indexing
- Reusable index across queries

**Trade-offs:**
- Requires embedding API (OpenAI)
- May miss relevant information if retrieval fails
- Requires initial indexing time

## Output Format

### Text Format (Default)

```
================================================================================
DRUG SIDE EFFECT FINDER - RESULTS
================================================================================

Mode: LLM
Disease: influenza
Timestamp: 2024-12-07T14:30:00

--------------------------------------------------------------------------------
PROCESSING INFORMATION
--------------------------------------------------------------------------------
Total Documents Processed: 30
Processing Time: 45.2s

Token Usage:
  Input Tokens: 25,000
  Output Tokens: 1,500
  Total Tokens: 26,500

--------------------------------------------------------------------------------
FINDINGS (5 total)
--------------------------------------------------------------------------------

FINDING #1
  Side Effect: Nausea and vomiting
  Document(s): Issues-01.txt, Issues-15.txt
  Drug: Oseltamivir
  Context: Common side effect reported in chemotherapy patients

FINDING #2
  ...
```

### JSON Format

```json
{
  "mode": "rag",
  "disease": "diabetes",
  "timestamp": "2024-12-07T14:30:00",
  "results": [
    {
      "side_effect": "Hypoglycemia",
      "documents": ["Issues-05.txt"],
      "drug": "Metformin",
      "confidence": "High",
      "context": "Blood sugar levels dropped below normal range"
    }
  ],
  "metadata": {
    "total_documents_processed": 30,
    "chunks_retrieved": 10,
    "processing_time_seconds": 15.5,
    "tokens_used": {
      "input": 5000,
      "output": 800,
      "total": 5800
    }
  }
}
```

## Performance Characteristics

### LLM Mode
- **Processing Time**: ~30-60 seconds for 30 documents
- **Token Usage**: ~20,000-40,000 tokens
- **Estimated Cost**: ~$0.10-$0.50 per query (varies by document size)

### RAG Mode
- **Initial Indexing**: ~15-30 seconds (one-time)
- **Query Time**: ~5-15 seconds
- **Token Usage**: ~3,000-8,000 tokens
- **Estimated Cost**: ~$0.02-$0.10 per query + embedding costs

## Project Structure

```
drug_side_effect_finder/
├── main.py                 # CLI entry point
├── config.py              # Configuration and constants
├── llm_mode.py            # LLM Full-Scan implementation
├── rag_mode.py            # RAG implementation
├── document_processor.py  # Document loading and chunking
├── embeddings.py          # Embedding generation
├── output_writer.py       # Result formatting and file writing
├── requirements.txt       # Python dependencies
├── .env.example          # Environment variables template
├── README.md             # This file
└── chroma_db/            # ChromaDB persistent storage (created automatically)
```

## Troubleshooting

### API Key Errors
```
Error: ANTHROPIC_API_KEY environment variable not set
```
**Solution**: Copy `.env.example` to `.env` and add your API keys

### Rate Limiting
The application implements exponential backoff for rate limits. If you see warnings about retries, the system is handling this automatically.

### Memory Issues
For very large document collections (>1GB), consider:
- Processing in smaller batches
- Using RAG mode (more memory efficient)
- Increasing system RAM

### ChromaDB Errors
```
Error: Collection already exists
```
**Solution**: Use `--rebuild-index` flag to recreate the index

## Advanced Usage

### Integrating into Other Applications

```python
from document_processor import DocumentProcessor
from llm_mode import LLMModeFinder

# Load documents
processor = DocumentProcessor()
documents = processor.load_documents("./medical_docs")

# Run analysis
finder = LLMModeFinder()
results = finder.find_side_effects(documents, "diabetes")

# Access findings
for finding in results['results']:
    print(f"Side Effect: {finding['side_effect']}")
    print(f"Documents: {finding['documents']}")
```

### Custom Configuration

Edit `config.py` to modify:
- Token limits per batch
- Number of chunks retrieved (RAG mode)
- Retry behavior
- Model selection

## License

This is a production example application for educational and research purposes.

## Support

For issues or questions, please check:
1. This README
2. Inline code documentation
3. Log files for detailed error messages

## Cost Estimation

**LLM Mode** (Claude Sonnet 4.5):
- Input: ~$3 per million tokens
- Output: ~$15 per million tokens
- Typical query: $0.10-$0.50

**RAG Mode**:
- Embeddings: ~$0.13 per million tokens (OpenAI text-embedding-3-small)
- Claude: Same as LLM mode but fewer tokens
- Typical query: $0.05-$0.15 (after initial indexing)

## Version History

- **1.0.0**: Initial release with LLM and RAG modes
