"""
Document loading, processing, and chunking utilities.
"""

import os
import logging
from typing import List, Dict, Tuple
from pathlib import Path
import tiktoken

from config import CHUNK_SIZE, CHUNK_OVERLAP

logger = logging.getLogger(__name__)


class Document:
    """Represents a medical document with metadata."""

    def __init__(self, filename: str, content: str, filepath: str):
        self.filename = filename
        self.content = content
        self.filepath = filepath
        self.token_count = 0

    def __repr__(self) -> str:
        return f"Document(filename={self.filename}, tokens={self.token_count})"


class DocumentChunk:
    """Represents a chunk of a document with metadata."""

    def __init__(self, text: str, document_name: str, chunk_id: int, start_pos: int, end_pos: int):
        self.text = text
        self.document_name = document_name
        self.chunk_id = chunk_id
        self.start_pos = start_pos
        self.end_pos = end_pos

    def to_metadata(self) -> Dict[str, any]:
        """Convert chunk metadata to dictionary."""
        return {
            "document_name": self.document_name,
            "chunk_id": self.chunk_id,
            "start_pos": self.start_pos,
            "end_pos": self.end_pos
        }

    def __repr__(self) -> str:
        return f"DocumentChunk(doc={self.document_name}, id={self.chunk_id})"


class DocumentProcessor:
    """Handles document loading, validation, and chunking."""

    def __init__(self, encoding_name: str = "cl100k_base"):
        """
        Initialize document processor.

        Args:
            encoding_name: Tiktoken encoding to use for token counting
        """
        self.encoding = tiktoken.get_encoding(encoding_name)
        logger.info(f"Initialized DocumentProcessor with encoding: {encoding_name}")

    def load_documents(self, directory: str) -> List[Document]:
        """
        Load all .txt documents from a directory.

        Args:
            directory: Path to directory containing .txt files

        Returns:
            List of Document objects

        Raises:
            ValueError: If directory doesn't exist or contains no .txt files
        """
        dir_path = Path(directory)

        if not dir_path.exists():
            raise ValueError(f"Directory does not exist: {directory}")

        if not dir_path.is_dir():
            raise ValueError(f"Path is not a directory: {directory}")

        txt_files = list(dir_path.glob("*.txt"))

        if not txt_files:
            raise ValueError(f"No .txt files found in directory: {directory}")

        logger.info(f"Found {len(txt_files)} .txt files in {directory}")

        documents = []
        for filepath in sorted(txt_files):
            try:
                doc = self._load_single_document(filepath)
                if doc:
                    documents.append(doc)
            except Exception as e:
                logger.error(f"Failed to load {filepath.name}: {e}")
                # Continue processing other documents

        logger.info(f"Successfully loaded {len(documents)} documents")
        return documents

    def _load_single_document(self, filepath: Path) -> Document:
        """
        Load a single document file.

        Args:
            filepath: Path to the document file

        Returns:
            Document object or None if loading fails
        """
        filename = filepath.name

        # Try UTF-8 first, fallback to latin-1
        encodings = ['utf-8', 'latin-1', 'cp1252']
        content = None

        for encoding in encodings:
            try:
                with open(filepath, 'r', encoding=encoding) as f:
                    content = f.read()
                break
            except UnicodeDecodeError:
                continue

        if content is None:
            logger.error(f"Could not decode {filename} with any supported encoding")
            return None

        if not content.strip():
            logger.warning(f"Document {filename} is empty")
            return None

        doc = Document(filename=filename, content=content, filepath=str(filepath))
        doc.token_count = len(self.encoding.encode(content))

        logger.debug(f"Loaded {filename}: {doc.token_count} tokens")
        return doc

    def chunk_document(self, document: Document, chunk_size: int = CHUNK_SIZE,
                      overlap: int = CHUNK_OVERLAP) -> List[DocumentChunk]:
        """
        Split document into overlapping chunks based on token count.

        Args:
            document: Document to chunk
            chunk_size: Target size of each chunk in tokens
            overlap: Number of overlapping tokens between chunks

        Returns:
            List of DocumentChunk objects
        """
        tokens = self.encoding.encode(document.content)
        chunks = []

        if len(tokens) <= chunk_size:
            # Document is small enough to be a single chunk
            chunk = DocumentChunk(
                text=document.content,
                document_name=document.filename,
                chunk_id=0,
                start_pos=0,
                end_pos=len(document.content)
            )
            chunks.append(chunk)
            logger.debug(f"{document.filename}: Single chunk (tokens: {len(tokens)})")
            return chunks

        # Create overlapping chunks
        chunk_id = 0
        start_idx = 0

        while start_idx < len(tokens):
            end_idx = min(start_idx + chunk_size, len(tokens))
            chunk_tokens = tokens[start_idx:end_idx]
            chunk_text = self.encoding.decode(chunk_tokens)

            # Find character positions (approximate)
            start_pos = len(self.encoding.decode(tokens[:start_idx]))
            end_pos = len(self.encoding.decode(tokens[:end_idx]))

            chunk = DocumentChunk(
                text=chunk_text,
                document_name=document.filename,
                chunk_id=chunk_id,
                start_pos=start_pos,
                end_pos=end_pos
            )
            chunks.append(chunk)

            chunk_id += 1
            start_idx += (chunk_size - overlap)

        logger.debug(f"{document.filename}: Split into {len(chunks)} chunks")
        return chunks

    def chunk_documents(self, documents: List[Document]) -> List[DocumentChunk]:
        """
        Chunk multiple documents.

        Args:
            documents: List of documents to chunk

        Returns:
            List of all document chunks
        """
        all_chunks = []
        for doc in documents:
            chunks = self.chunk_document(doc)
            all_chunks.extend(chunks)

        logger.info(f"Created {len(all_chunks)} chunks from {len(documents)} documents")
        return all_chunks

    def batch_documents(self, documents: List[Document],
                       max_tokens: int) -> List[List[Document]]:
        """
        Batch documents to fit within token limits.

        Args:
            documents: List of documents to batch
            max_tokens: Maximum tokens per batch

        Returns:
            List of document batches
        """
        batches = []
        current_batch = []
        current_tokens = 0

        for doc in documents:
            # Check if adding this doc would exceed limit
            if current_tokens + doc.token_count > max_tokens and current_batch:
                # Save current batch and start new one
                batches.append(current_batch)
                current_batch = [doc]
                current_tokens = doc.token_count
            else:
                current_batch.append(doc)
                current_tokens += doc.token_count

        # Add final batch
        if current_batch:
            batches.append(current_batch)

        logger.info(f"Created {len(batches)} batches from {len(documents)} documents")
        for i, batch in enumerate(batches):
            total_tokens = sum(d.token_count for d in batch)
            logger.debug(f"Batch {i+1}: {len(batch)} docs, {total_tokens} tokens")

        return batches

    def count_tokens(self, text: str) -> int:
        """Count tokens in a text string."""
        return len(self.encoding.encode(text))
