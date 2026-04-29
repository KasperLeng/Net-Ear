from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class JiraTicket:
    ticket_key: str
    summary: str
    project: Optional[str] = None
    description: Optional[str] = None
    issue_type: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    labels: list[str] = field(default_factory=list)
    components: list[str] = field(default_factory=list)
    reporter: Optional[str] = None
    assignee: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    cluster_id: Optional[int] = None


@dataclass
class SimilarTicket:
    ticket_key: str
    summary: str
    project: Optional[str]
    status: Optional[str]
    issue_type: Optional[str]
    priority: Optional[str]
    similarity: float


