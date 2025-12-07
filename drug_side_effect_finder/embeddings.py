"""
Embedding generation utilities for RAG mode.
"""

import logging
import time
from typing import List
import openai
from openai import OpenAI

from config import OPENAI_API_KEY, EMBEDDING_MODEL, MAX_RETRIES, RETRY_DELAY, MAX_RETRY_DELAY

logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """Generates embeddings using OpenAI's embedding models."""

    def __init__(self, api_key: str = OPENAI_API_KEY, model: str = EMBEDDING_MODEL):
        """
        Initialize embedding generator.

        Args:
            api_key: OpenAI API key
            model: Embedding model to use
        """
        if not api_key:
            raise ValueError("OpenAI API key not provided")

        self.client = OpenAI(api_key=api_key)
        self.model = model
        logger.info(f"Initialized EmbeddingGenerator with model: {model}")

    def generate_embedding(self, text: str, retry_count: int = 0) -> List[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed
            retry_count: Current retry attempt

        Returns:
            Embedding vector as list of floats

        Raises:
            Exception: If all retries fail
        """
        try:
            response = self.client.embeddings.create(
                input=text,
                model=self.model
            )
            return response.data[0].embedding

        except Exception as e:
            if retry_count < MAX_RETRIES:
                delay = min(RETRY_DELAY * (2 ** retry_count), MAX_RETRY_DELAY)
                logger.warning(f"Embedding generation failed, retrying in {delay}s: {e}")
                time.sleep(delay)
                return self.generate_embedding(text, retry_count + 1)
            else:
                logger.error(f"Embedding generation failed after {MAX_RETRIES} retries: {e}")
                raise

    def generate_embeddings_batch(self, texts: List[str],
                                  batch_size: int = 100) -> List[List[float]]:
        """
        Generate embeddings for multiple texts in batches.

        Args:
            texts: List of texts to embed
            batch_size: Number of texts per API call

        Returns:
            List of embedding vectors
        """
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            logger.debug(f"Generating embeddings for batch {i//batch_size + 1} "
                        f"({len(batch)} texts)")

            try:
                response = self.client.embeddings.create(
                    input=batch,
                    model=self.model
                )
                batch_embeddings = [data.embedding for data in response.data]
                all_embeddings.extend(batch_embeddings)

            except Exception as e:
                logger.error(f"Batch embedding generation failed: {e}")
                # Fallback to individual generation
                logger.info("Falling back to individual embedding generation")
                for text in batch:
                    embedding = self.generate_embedding(text)
                    all_embeddings.append(embedding)

        logger.info(f"Generated {len(all_embeddings)} embeddings")
        return all_embeddings
