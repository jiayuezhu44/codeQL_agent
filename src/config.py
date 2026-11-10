import os
import chromadb
from dotenv import load_dotenv

load_dotenv()

QL_CODER_ROOT_DIR = os.path.join(os.path.dirname(__file__), "..")
# Python query pack root; the fetcher excludes Security directories.
_CODEQL_HOME = os.environ.get("CODEQL_HOME", os.path.join(QL_CODER_ROOT_DIR, "codeql_runtime", "codeql"))
QUERY_QLPACK_PATH = os.environ.get(
    "QUERY_QLPACK_PATH",
    f"{_CODEQL_HOME}/qlpacks/codeql/python-queries/1.8.12",
)
# Only load the semmle subtree of the Python library pack.
LIBRARY_QLPACK_PATH = os.environ.get(
    "LIBRARY_QLPACK_PATH",
    f"{_CODEQL_HOME}/qlpacks/codeql/python-all/7.2.7/semmle",
)
CODEQL_LSP_MCP_PATH = os.environ.get(
    "CODEQL_LSP_MCP_PATH",
    os.path.join(QL_CODER_ROOT_DIR, "tools", "codeql-lsp-mcp"),
)
CODEQL_PATH = os.environ.get(
    "CODEQL_PATH",
    os.path.join(_CODEQL_HOME, "codeql.exe" if os.name == "nt" else "codeql"),
)
# ChromaDB connection settings
# Set CHROMA_HOST to use HTTP client (Docker/remote), unset for local PersistentClient
CHROMA_HOST = os.environ.get("CHROMA_HOST", None)
CHROMA_PORT = int(os.environ.get("CHROMA_PORT", "8000"))
CHROMA_AUTH_TOKEN = os.environ.get("CHROMA_AUTH_TOKEN", "test")
CHROMA_DB_PATH = os.environ.get(
    "CHROMA_DB_PATH",
    os.path.join(QL_CODER_ROOT_DIR, "knowledge_base", "chroma_db")
)

def get_chroma_client() -> chromadb.ClientAPI:
    """Return a ChromaDB client based on environment configuration.

    - If CHROMA_HOST is set: returns HttpClient (for Docker / remote ChromaDB server)
    - Otherwise: returns PersistentClient (for local development)
    """
    if CHROMA_HOST:
        return chromadb.HttpClient(
            host=CHROMA_HOST,
            port=CHROMA_PORT,
            headers={"Authorization": f"Bearer {CHROMA_AUTH_TOKEN}"} if CHROMA_AUTH_TOKEN else None,
        )
    else:
        os.makedirs(CHROMA_DB_PATH, exist_ok=True)
        return chromadb.PersistentClient(path=CHROMA_DB_PATH)
