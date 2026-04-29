import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.jira_embeddings.connection import get_connection


def pytest_addoption(parser):
    parser.addoption("--ticket-key", default=None, help="Jira ticket key to use as the similarity reference")
    parser.addoption("--n", type=int, default=3, help="Number of similar tickets to return")
    parser.addoption("--keywords", default=None, help="Sentence or keywords to search similar tickets")


@pytest.fixture(scope="session")
def db_conn():
    conn = get_connection()
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def ticket_key(request):
    return request.config.getoption("--ticket-key")


@pytest.fixture(scope="session")
def n(request):
    return request.config.getoption("--n")


@pytest.fixture(scope="session")
def keywords(request):
    return request.config.getoption("--keywords")
