import os
import ssl
import httpx

# Corporate network proxy intercepts TLS — disable cert verification for model downloads
ssl._create_default_https_context = ssl._create_unverified_context
os.environ["HF_HUB_DISABLE_SSL_VERIFICATION"] = "1"
os.environ["CURL_CA_BUNDLE"] = ""
os.environ["REQUESTS_CA_BUNDLE"] = ""

# huggingface_hub uses httpx internally — patch it to skip SSL verification
_original_httpx_init = httpx.Client.__init__
def _httpx_no_verify(self, *args, **kwargs):
    kwargs["verify"] = False
    _original_httpx_init(self, *args, **kwargs)
httpx.Client.__init__ = _httpx_no_verify

from sentence_transformers import SentenceTransformer
from .models import JiraTicket

EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
EMBEDDING_DIM = 384  # all-MiniLM-L6-v2: 384 | all-mpnet-base-v2: 768

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def ticket_to_text(ticket: JiraTicket) -> str:
    parts = [f"{ticket.ticket_key}: {ticket.summary}"]
    if ticket.project:
        parts.append(f"Project: {ticket.project}")
    if ticket.description:
        parts.append(ticket.description)
    if ticket.status:
        parts.append(f"Status: {ticket.status}")
    if ticket.issue_type:
        parts.append(f"Type: {ticket.issue_type}")
    if ticket.priority:
        parts.append(f"Priority: {ticket.priority}")
    if ticket.labels:
        parts.append(f"Labels: {', '.join(ticket.labels)}")
    if ticket.components:
        parts.append(f"Components: {', '.join(ticket.components)}")
    return "\n".join(parts)


def embed_ticket(ticket: JiraTicket) -> list[float]:
    return embed_text(ticket_to_text(ticket))


def embed_text(text: str) -> list[float]:
    return _get_model().encode(text).tolist()
