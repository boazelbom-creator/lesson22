"""
RAG Mode: Use ChromaDB for document retrieval and Claude for analysis.
"""

import logging
import time
import os
from typing import List, Dict, Any
from pathlib import Path
import chromadb
from chromadb.config import Settings
from anthropic import Anthropic
import anthropic

from config import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    CHROMADB_PERSIST_DIR,
    COLLECTION_NAME,
    TOP_K_CHUNKS,
    CLAUDE_MAX_TOKENS,
    CLAUDE_TEMPERATURE,
    MAX_RETRIES,
    RETRY_DELAY,
    MAX_RETRY_DELAY
)
from document_processor import Document, DocumentProcessor, DocumentChunk
from embeddings import EmbeddingGenerator

logger = logging.getLogger(__name__)


class RAGModeFinder:
    """Find drug side effects using RAG (Retrieval-Augmented Generation)."""

    def __init__(self, api_key: str = ANTHROPIC_API_KEY,
                 persist_directory: str = CHROMADB_PERSIST_DIR,
                 rebuild_index: bool = False):
        """
        Initialize RAG mode finder.

        Args:
            api_key: Anthropic API key
            persist_directory: Directory for ChromaDB persistence
            rebuild_index: Whether to rebuild the vector index
        """
        if not api_key:
            raise ValueError("Anthropic API key not provided")

        self.client = Anthropic(api_key=api_key)
        self.doc_processor = DocumentProcessor()
        self.embedding_generator = EmbeddingGenerator()
        self.persist_directory = persist_directory
        self.rebuild_index = rebuild_index

        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.embedding_time = 0
        self.retrieval_time = 0

        # Initialize ChromaDB
        self._init_chromadb()

        logger.info(f"Initialized RAGModeFinder with model: {CLAUDE_MODEL}")

    def _init_chromadb(self):
        """Initialize ChromaDB client and collection."""
        # Create persist directory if it doesn't exist
        Path(self.persist_directory).mkdir(parents=True, exist_ok=True)

        # Initialize client
        self.chroma_client = chromadb.PersistentClient(
            path=self.persist_directory
        )

        logger.info(f"ChromaDB initialized at: {self.persist_directory}")

    def index_documents(self, documents: List[Document]) -> int:
        """
        Index documents into ChromaDB.

        Args:
            documents: List of documents to index

        Returns:
            Number of chunks indexed
        """
        logger.info(f"Indexing {len(documents)} documents...")

        # Check if collection exists
        try:
            existing_collections = [c.name for c in self.chroma_client.list_collections()]
            if COLLECTION_NAME in existing_collections:
                if self.rebuild_index:
                    logger.info(f"Deleting existing collection: {COLLECTION_NAME}")
                    self.chroma_client.delete_collection(COLLECTION_NAME)
                else:
                    logger.info(f"Collection {COLLECTION_NAME} already exists, using existing index")
                    self.collection = self.chroma_client.get_collection(COLLECTION_NAME)
                    count = self.collection.count()
                    logger.info(f"Existing collection has {count} chunks")
                    return count
        except Exception as e:
            logger.warning(f"Error checking collections: {e}")

        # Create new collection
        self.collection = self.chroma_client.create_collection(
            name=COLLECTION_NAME,
            metadata={"description": "Medical documents for drug side effect analysis"}
        )

        # Chunk documents
        logger.info("Chunking documents...")
        chunks = self.doc_processor.chunk_documents(documents)

        # Generate embeddings
        logger.info(f"Generating embeddings for {len(chunks)} chunks...")
        start_time = time.time()

        chunk_texts = [chunk.text for chunk in chunks]
        embeddings = self.embedding_generator.generate_embeddings_batch(chunk_texts)

        self.embedding_time += time.time() - start_time
        logger.info(f"Embedding generation took {time.time() - start_time:.2f}s")

        # Add to collection
        logger.info("Adding chunks to ChromaDB...")
        ids = [f"{chunk.document_name}_{chunk.chunk_id}" for chunk in chunks]
        metadatas = [chunk.to_metadata() for chunk in chunks]

        # Add in batches to avoid memory issues
        batch_size = 100
        for i in range(0, len(chunks), batch_size):
            end_idx = min(i + batch_size, len(chunks))
            self.collection.add(
                ids=ids[i:end_idx],
                embeddings=embeddings[i:end_idx],
                documents=chunk_texts[i:end_idx],
                metadatas=metadatas[i:end_idx]
            )

        logger.info(f"Successfully indexed {len(chunks)} chunks")
        return len(chunks)

    def find_side_effects(self, documents: List[Document], disease: str) -> Dict[str, Any]:
        """
        Find drug side effects related to a disease using RAG.

        Args:
            documents: List of documents (will be indexed if needed)
            disease: Disease name to search for

        Returns:
            Dictionary containing results and metadata
        """
        start_time = time.time()

        # Index documents if not already done
        chunks_indexed = self.index_documents(documents)

        # Ensure collection is loaded
        if not hasattr(self, 'collection'):
            self.collection = self.chroma_client.get_collection(COLLECTION_NAME)

        # Create query for retrieval
        query = f"drug side effects related to {disease}"
        logger.info(f"Searching for: {query}")

        # Retrieve relevant chunks
        retrieval_start = time.time()
        retrieved_chunks = self._retrieve_relevant_chunks(query)
        self.retrieval_time = time.time() - retrieval_start

        logger.info(f"Retrieved {len(retrieved_chunks)} chunks in {self.retrieval_time:.2f}s")

        # Analyze retrieved chunks with Claude
        findings = self._analyze_with_llm(retrieved_chunks, disease)

        processing_time = time.time() - start_time

        return {
            "mode": "rag",
            "disease": disease,
            "results": findings,
            "metadata": {
                "total_documents_processed": len(documents),
                "chunks_indexed": chunks_indexed,
                "chunks_retrieved": len(retrieved_chunks),
                "processing_time_seconds": round(processing_time, 2),
                "embedding_time_seconds": round(self.embedding_time, 2),
                "retrieval_time_seconds": round(self.retrieval_time, 2),
                "tokens_used": {
                    "input": self.total_input_tokens,
                    "output": self.total_output_tokens,
                    "total": self.total_input_tokens + self.total_output_tokens
                }
            }
        }

    def _retrieve_relevant_chunks(self, query: str) -> List[Dict[str, Any]]:
        """
        Retrieve relevant chunks from ChromaDB.

        Args:
            query: Search query

        Returns:
            List of retrieved chunk dictionaries
        """
        # Generate query embedding
        query_embedding = self.embedding_generator.generate_embedding(query)

        # Query collection
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=TOP_K_CHUNKS
        )

        # Format results
        chunks = []
        if results['documents'] and results['documents'][0]:
            for i, doc_text in enumerate(results['documents'][0]):
                chunk = {
                    "text": doc_text,
                    "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                    "distance": results['distances'][0][i] if results['distances'] else None
                }
                chunks.append(chunk)

        return chunks

    def _analyze_with_llm(self, chunks: List[Dict[str, Any]], disease: str,
                         retry_count: int = 0) -> List[Dict[str, Any]]:
        """
        Analyze retrieved chunks with Claude to extract findings.

        Args:
            chunks: Retrieved document chunks
            disease: Disease name
            retry_count: Current retry attempt

        Returns:
            List of findings
        """
        if not chunks:
            logger.warning("No chunks retrieved for analysis")
            return []

        # Build prompt with retrieved context
        prompt = self._build_rag_prompt(chunks, disease)

        try:
            response = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=CLAUDE_MAX_TOKENS,
                temperature=CLAUDE_TEMPERATURE,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            # Track token usage
            self.total_input_tokens += response.usage.input_tokens
            self.total_output_tokens += response.usage.output_tokens

            logger.info(f"LLM analysis completed. "
                       f"Tokens: {response.usage.input_tokens} in, "
                       f"{response.usage.output_tokens} out")

            # Parse response
            findings = self._parse_rag_response(response.content[0].text)

            return findings

        except anthropic.RateLimitError as e:
            if retry_count < MAX_RETRIES:
                delay = min(RETRY_DELAY * (2 ** retry_count), MAX_RETRY_DELAY)
                logger.warning(f"Rate limit hit, retrying in {delay}s")
                time.sleep(delay)
                return self._analyze_with_llm(chunks, disease, retry_count + 1)
            else:
                logger.error(f"Analysis failed after {MAX_RETRIES} retries")
                raise

        except Exception as e:
            logger.error(f"Error analyzing chunks: {e}")
            if retry_count < MAX_RETRIES:
                delay = min(RETRY_DELAY * (2 ** retry_count), MAX_RETRY_DELAY)
                logger.warning(f"Retrying in {delay}s")
                time.sleep(delay)
                return self._analyze_with_llm(chunks, disease, retry_count + 1)
            raise

    def _build_rag_prompt(self, chunks: List[Dict[str, Any]], disease: str) -> str:
        """
        Build prompt for RAG analysis.

        Args:
            chunks: Retrieved chunks
            disease: Disease name

        Returns:
            Complete prompt string
        """
        # Format chunks
        chunk_texts = []
        for i, chunk in enumerate(chunks, 1):
            doc_name = chunk['metadata'].get('document_name', 'Unknown')
            chunk_id = chunk['metadata'].get('chunk_id', 'Unknown')
            text = chunk['text']

            chunk_texts.append(f"=== EXCERPT #{i} ===\n"
                             f"Source: {doc_name} (chunk {chunk_id})\n"
                             f"Content: {text}\n")

        excerpts = "\n".join(chunk_texts)

        return f"""You are a medical information specialist analyzing document excerpts for drug side effects.

Your task: Based ONLY on the provided excerpts below, identify drug side effects related to {disease}.

For each side effect you find:
1. Provide a clear description of the side effect
2. List the exact source document name(s)
3. Include the drug name if explicitly mentioned
4. Assess confidence based on how clearly the excerpt states the information
5. Include relevant quotes from the excerpts

Output your findings in the following structured format:

FINDING #1
Side Effect: [Clear description]
Document(s): [Exact document filename(s), comma-separated]
Drug: [Drug name if mentioned, otherwise "Not specified"]
Confidence: [High/Medium/Low]
Evidence: [Brief relevant quote from excerpt]

FINDING #2
...

If no side effects related to {disease} are found in the excerpts, respond with: "NO FINDINGS"

IMPORTANT:
- ONLY report information explicitly stated in the excerpts
- Do NOT infer or add information not present in the excerpts
- Be precise about source documents
- Use exact document names from the "Source:" lines

Retrieved excerpts:

{excerpts}"""

    def _parse_rag_response(self, response_text: str) -> List[Dict[str, Any]]:
        """
        Parse Claude's RAG response into structured findings.

        Args:
            response_text: Response text from Claude

        Returns:
            List of finding dictionaries
        """
        findings = []

        # Check for no findings
        if "NO FINDINGS" in response_text.upper():
            logger.info("No findings in retrieved chunks")
            return findings

        # Split by FINDING markers
        parts = response_text.split("FINDING #")

        for part in parts[1:]:  # Skip first empty part
            try:
                finding = self._parse_single_rag_finding(part)
                if finding:
                    findings.append(finding)
            except Exception as e:
                logger.warning(f"Failed to parse finding: {e}")
                continue

        logger.info(f"Parsed {len(findings)} findings from RAG analysis")
        return findings

    def _parse_single_rag_finding(self, finding_text: str) -> Dict[str, Any]:
        """
        Parse a single RAG finding from response text.

        Args:
            finding_text: Text of one finding

        Returns:
            Finding dictionary or None if parsing fails
        """
        lines = finding_text.strip().split('\n')
        finding = {
            "side_effect": "",
            "documents": [],
            "drug": "Not specified",
            "confidence": "Medium",
            "context": ""
        }

        for line in lines:
            line = line.strip()
            if line.startswith("Side Effect:"):
                finding["side_effect"] = line.replace("Side Effect:", "").strip()
            elif line.startswith("Document(s):"):
                docs = line.replace("Document(s):", "").strip()
                finding["documents"] = [d.strip() for d in docs.split(',')]
            elif line.startswith("Drug:"):
                finding["drug"] = line.replace("Drug:", "").strip()
            elif line.startswith("Confidence:"):
                finding["confidence"] = line.replace("Confidence:", "").strip()
            elif line.startswith("Evidence:"):
                finding["context"] = line.replace("Evidence:", "").strip()

        # Validate finding has minimum required fields
        if finding["side_effect"] and finding["documents"]:
            return finding

        return None
