"""
Configuration and constants for the drug side effect finder application.
"""

import os
from typing import Final

# API Configuration
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

# Model Configuration
CLAUDE_MODEL: Final[str] = "claude-sonnet-4-5-20250929"
EMBEDDING_MODEL: Final[str] = "text-embedding-3-small"

# Document Processing Configuration
CHUNK_SIZE: Final[int] = 800  # tokens
CHUNK_OVERLAP: Final[int] = 150  # tokens
MAX_TOKENS_PER_BATCH: Final[int] = 90000  # Leave headroom for Claude's 100k context
DOCS_PER_BATCH: Final[int] = 5  # Conservative estimate for batch processing

# RAG Configuration
CHROMADB_PERSIST_DIR: Final[str] = "./chroma_db"
COLLECTION_NAME: Final[str] = "medical_documents_side_effects"
TOP_K_CHUNKS: Final[int] = 10  # Number of chunks to retrieve

# API Configuration
MAX_RETRIES: Final[int] = 3
RETRY_DELAY: Final[float] = 1.0  # seconds
MAX_RETRY_DELAY: Final[float] = 10.0  # seconds

# Claude API Configuration
CLAUDE_MAX_TOKENS: Final[int] = 4000  # Max tokens for Claude response
CLAUDE_TEMPERATURE: Final[float] = 0.0  # Deterministic for medical information

# Logging Configuration
LOG_FORMAT: Final[str] = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT: Final[str] = "%Y-%m-%d %H:%M:%S"

# Output Configuration
OUTPUT_DIR: Final[str] = "./output"
LOGS_DIR: Final[str] = "./logs"
