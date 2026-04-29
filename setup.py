from setuptools import setup, find_packages

setup(
    name="maichael",
    version="0.1.0",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    python_requires=">=3.10",
    install_requires=[
        "sentence-transformers>=3.0.0",
        "psycopg2-binary>=2.9.0",
        "pgvector>=0.3.0",
        "numpy>=1.24.0",
    ],
    entry_points={
        "console_scripts": [
            "ingest=jira_embeddings.ingest:main",
        ],
    },
)
