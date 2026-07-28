from typing import List, Optional, Union

from langchain_community.embeddings import CacheBackedEmbeddings
from langchain_openai import OpenAIEmbeddings
from app.core.config import logger


def get_embedding_model() -> OpenAIEmbeddings:
    """
    Get the embedding model from the embedding model type.
    """
    underlying_embeddings = OpenAIEmbeddings()
    logger.info(f"Loaded embedding model: {underlying_embeddings.model}")
    return underlying_embeddings
