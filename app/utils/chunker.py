# preprocess_service/app/utils/chunker.py

from app.utils.logger import setup_logger
from app.core.config import settings # Import settings to get params
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core import Document
from typing import List, Dict, Any

logger = setup_logger(__name__)

def get_chunks_from_text(text: str) -> List[Dict[str, Any]]:
    """
    Chunks the input text using LlamaIndex SentenceSplitter based on config.
    Returns a list of dictionaries, each containing 'text' and 'metadata'.
    """
    chunk_size = settings.CHUNK_SIZE
    chunk_overlap = settings.CHUNK_OVERLAP
    logger.info(f"Starting chunking with size={chunk_size}, overlap={chunk_overlap}")

    if not text:
        logger.warning("Input text is empty, returning no chunks.")
        return []

    try:
        # 1. Create a LlamaIndex Document object
        # We can add preliminary metadata here if available,
        # otherwise LlamaIndex adds basic file metadata if loaded from file.
        # For raw text, metadata might be minimal initially.
        doc = Document(text=text, metadata={"source": "raw_text_input"})

        # 2. Initialize the splitter from settings
        splitter = SentenceSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            # paragraph_separator="\n\n\n", # Example: Customize separators
            # secondary_chunking_regex=None, # Example: Customize splitting
        )

        # 3. Get nodes (chunks)
        nodes = splitter.get_nodes_from_documents([doc])

        # 4. Format the output
        chunks_data = []
        for i, node in enumerate(nodes):
            chunk_text = node.get_content()
            # Combine original node metadata with our index
            metadata = node.metadata or {}
            metadata["internal_index"] = i # Add our own index if needed
            chunks_data.append({"text": chunk_text, "metadata": metadata})

        logger.info(f"LlamaIndex generated {len(chunks_data)} chunks (nodes).")
        return chunks_data

    except Exception as e:
        logger.error(f"Error during LlamaIndex chunking: {e}", exc_info=True)
        # Depending on requirements, either raise the error or return empty/partial list
        raise RuntimeError(f"Failed to chunk document: {e}") from e
