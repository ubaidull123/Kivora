"""Kivora — a local-first student workspace."""

import os

__version__ = "0.1.5"

# Kivora promises no telemetry: never let an inherited LangSmith/LangChain
# tracing variable ship workspace content to a third party.
for _name in (
    "LANGSMITH_TRACING",
    "LANGCHAIN_TRACING_V2",
    "LANGCHAIN_TRACING",
    "LANGSMITH_TRACING_V2",
):
    os.environ[_name] = "false"

# Agent checkpoints (and restored backups) are deserialised by LangGraph. Only
# allow-listed types may be reconstructed, never arbitrary importable classes.
os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")
