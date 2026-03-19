"""Central configuration for notesearch."""
import os
from pathlib import Path

# Root paths
ROOT_DIR = Path(__file__).parent.parent
NOTES_DIR = ROOT_DIR / "notes"
DATA_DIR = ROOT_DIR / "data"
CHROMA_DIR = DATA_DIR / ".chroma"
CACHE_DIR = DATA_DIR / "cache" / "mathpix"
INDEX_STATE_PATH = DATA_DIR / ".index_state.json"

# Ensure data dirs exist
CHROMA_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# --- Ingestion exclusions ---

# Directory names to prune entirely (anywhere in tree)
PRUNE_DIRS = {
    "venv", ".venv", "site-packages", "__pycache__",
    "javafx-sdk", "node_modules", ".git",
}

# Subdirectory path fragments to skip entirely
PRUNE_PATH_FRAGMENTS = [
    "CSMT183",       # PMC corpus — exclude entirely
    "javafx-sdk",    # JavaFX SDK source (prefix match covers javafx-sdk-19 etc.)
    "PhotoEditorLibraries",  # Third-party library sources
]

# File extensions to skip
SKIP_EXTENSIONS = {
    ".pyc", ".so", ".dylib", ".class", ".DS_Store",
    ".zip", ".mat", ".env",
}

# Credential filename patterns (glob-style substrings, case-insensitive)
CREDENTIAL_PATTERNS = [
    "PAT", "password", "secret", "token", "credential",
]
CREDENTIAL_EXTENSIONS = {".pem", ".key", ".private"}

# Supported file extensions for parsing
SUPPORTED_EXTENSIONS = {
    # PDFs
    ".pdf",
    # Code
    ".py", ".java", ".R", ".sql", ".pl", ".Rmd",
    # Docs
    ".docx",
    # Notebooks
    ".ipynb",
    # Text/Markdown
    ".txt", ".md",
    # C/C++ (treat as code)
    ".c", ".cpp", ".h",
    # Shell
    ".sh",
}

# --- PDF config ---
MAX_PDF_PAGES = 50
MAX_PDF_SIZE_MB = 20
SCANNED_CHARS_PER_PAGE_THRESHOLD = 50  # below this → use Mathpix

# --- Chunking config ---
PROSE_CHUNK_TOKENS = 800
PROSE_CHUNK_OVERLAP = 100
MATH_CHUNK_TOKENS = 400
MATH_CHUNK_OVERLAP = 80
CODE_CHUNK_MAX_LINES = 150

# Approx chars per token (rough estimate for splitting)
CHARS_PER_TOKEN = 4

# Course prefixes that get math chunking
MATH_COURSE_PREFIXES = ("MATH", "PHYS", "ENGR", "CHEM")

# --- Embeddings ---
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
EMBEDDING_BATCH_SIZE = 64

# --- ChromaDB ---
CHROMA_COLLECTION = "notes"
TOP_K_RESULTS = 8
MAX_CHUNKS_PER_FILE = 2  # dedup limit

# --- Claude ---
CLAUDE_MODEL = "claude-sonnet-4-6"
MAX_CONTEXT_TOKENS = 8000

# --- Credentials (loaded from .env) ---
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
MATHPIX_APP_ID = os.getenv("MATHPIX_APP_ID", "")
MATHPIX_APP_KEY = os.getenv("MATHPIX_APP_KEY", "")
