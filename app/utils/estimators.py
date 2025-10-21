import tiktoken
import math
from functools import lru_cache
from .logger import setup_logger
from app.core.config import Settings # Import Settings

logger = setup_logger(__name__)

# Cache tokenizer loading
@lru_cache()
def get_tokenizer(tokenizer_name: str):
    """Loads and returns a tiktoken tokenizer, handling potential errors."""
    try:
        logger.info(f"Loading tokenizer: {tokenizer_name}")
        return tiktoken.get_encoding(tokenizer_name)
    except Exception as e:
        logger.error(f"Failed to load tokenizer '{tokenizer_name}': {e}", exc_info=True)
        # Fallback or raise error? Using cl100k_base as a common default fallback.
        try:
            logger.warning("Falling back to cl100k_base tokenizer.")
            return tiktoken.get_encoding("cl100k_base")
        except Exception as fallback_e:
            logger.error(f"Failed to load fallback tokenizer: {fallback_e}", exc_info=True)
            raise ValueError(f"Could not load tokenizer '{tokenizer_name}' or fallback.") from e

def estimate_tokens(text: str, tokenizer_name: str) -> int:
    """Estimates the number of tokens in a given text."""
    if not text:
        return 0
    try:
        tokenizer = get_tokenizer(tokenizer_name)
        tokens = tokenizer.encode(text)
        return len(tokens)
    except Exception as e:
        logger.error(f"Error estimating tokens: {e}", exc_info=True)
        # Fallback heuristic: ~4 chars per token (very rough)
        return math.ceil(len(text) / 4)

def estimate_chunks(num_tokens: int, chunk_size: int, chunk_overlap: int) -> int:
    """Estimates the number of chunks based on tokens and overlap."""
    if num_tokens == 0:
        return 0
    if chunk_size <= chunk_overlap:
        logger.warning("Chunk size should be greater than chunk overlap for meaningful estimation.")
        return 1 # Avoid division by zero or negative numbers

    # Each chunk covers 'chunk_size' tokens, but advances by 'chunk_size - chunk_overlap'
    effective_chunk_step = chunk_size - chunk_overlap
    # Calculate chunks needed, ensuring we cover the last part
    num_chunks = math.ceil(num_tokens / effective_chunk_step)
    # A simpler, often sufficient estimation if overlap isn't huge:
    # num_chunks = math.ceil(num_tokens / chunk_size)
    return max(1, int(num_chunks)) # Ensure at least one chunk if there's text

def estimate_llm_cost(
    num_chunks: int,
    avg_tokens_per_chunk: int, # Estimated tokens in the chunk text itself
    avg_tokens_context: int, # Estimated tokens for the context (list of existing epics)
    avg_tokens_completion: int, # Estimated tokens in the LLM response
    input_cost_per_million: float,
    output_cost_per_million: float
) -> float:
    """Estimates the total LLM cost for processing all chunks."""
    if num_chunks == 0:
        return 0.0

    # Estimate tokens per call
    tokens_per_input_call = avg_tokens_per_chunk + avg_tokens_context
    tokens_per_output_call = avg_tokens_completion

    # Calculate cost per call
    cost_per_input = (tokens_per_input_call / 1_000_000) * input_cost_per_million
    cost_per_output = (tokens_per_output_call / 1_000_000) * output_cost_per_million
    cost_per_call = cost_per_input + cost_per_output

    # Total estimated cost
    total_cost = num_chunks * cost_per_call
    return round(total_cost, 6) # Return cost rounded to reasonable precision


def get_estimates(text: str, settings: Settings) -> dict:
    """Orchestrates the estimation process."""
    logger.info("Starting estimation process...")

    char_count = len(text)
    word_count = len(text.split()) # Simple split estimation

    # Estimate input tokens
    estimated_input_toks = estimate_tokens(text, settings.TOKENIZER_NAME)
    logger.info(f"Estimated input tokens: {estimated_input_toks}")

    # Estimate chunks
    estimated_chks = estimate_chunks(
        estimated_input_toks,
        settings.CHUNK_SIZE,
        settings.CHUNK_OVERLAP
    )
    logger.info(f"Estimated chunks: {estimated_chks}")

    # --- Estimate LLM Cost ---
    # These are heuristics and might need refinement!
    # Avg tokens per chunk text (can be approximated from total tokens / chunks)
    avg_tokens_per_chunk_text = math.ceil(estimated_input_toks / estimated_chks) if estimated_chks > 0 else 0
    # Avg tokens for context (grows, use a heuristic - e.g., assume avg 10 epics with 50 tokens each?)
    avg_tokens_context_heuristic = 500 # TODO: Refine this heuristic
    # Avg tokens for completion (based on expected JSON size for new epics/IDs)
    avg_tokens_completion_heuristic = 100 # TODO: Refine this heuristic

    # Get costs from settings (example for OpenAI GPT-3.5)
    # TODO: Make this dynamic based on settings.CHOSEN_LLM and settings.OPENAI_MODEL etc.
    input_cost = settings.OPENAI_GPT35_INPUT_COST_PER_MILLION
    output_cost = settings.OPENAI_GPT35_OUTPUT_COST_PER_MILLION

    estimated_cost = estimate_llm_cost(
        estimated_chks,
        avg_tokens_per_chunk_text,
        avg_tokens_context_heuristic,
        avg_tokens_completion_heuristic,
        input_cost,
        output_cost
    )
    logger.info(f"Estimated LLM cost: ${estimated_cost:.6f}")

    return {
        "chars": char_count,
        "words": word_count,
        "estimated_input_tokens": estimated_input_toks,
        "estimated_chunks": estimated_chks,
        "estimated_llm_cost": estimated_cost,
        "cost_currency": "USD" # Hardcoded for now
    }
