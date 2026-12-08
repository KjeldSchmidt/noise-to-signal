"""Langfuse CallbackHandler wiring + flush for serverless workers."""

from __future__ import annotations

import os
from typing import Any


def tracing_enabled() -> bool:
    """True when Langfuse public + secret keys are present."""
    return bool(
        (os.environ.get("LANGFUSE_PUBLIC_KEY") or "").strip()
        and (os.environ.get("LANGFUSE_SECRET_KEY") or "").strip()
    )


def _langfuse_tags() -> list[str]:
    tags_raw = (os.environ.get("LANGFUSE_TAGS") or "").strip()
    if not tags_raw:
        return []
    return [t.strip() for t in tags_raw.split(",") if t.strip()]


def invoke_tracing_config(run_name: str) -> dict[str, Any]:
    """
    ``RunnableConfig`` fragment for a top-level graph/chain ``invoke``.

    Attach the Langfuse ``CallbackHandler`` here — not on ``init_chat_model`` —
    so nested LLM/tool calls become child observations of one trace. Model-level
    callbacks each open a new root trace (e.g. tool-calling turn vs finalize).

    Pass a distinct ``name=...`` to ``init_chat_model`` (e.g. ``news-chat-answer``)
    so generation observations are not all labeled ``ChatBedrockConverse``.
    """
    config: dict[str, Any] = {"run_name": run_name}
    if not tracing_enabled():
        return config

    from langfuse.langchain import CallbackHandler

    os.environ.setdefault("LANGCHAIN_CALLBACKS_BACKGROUND", "false")
    config["callbacks"] = [CallbackHandler()]
    tags = _langfuse_tags()
    if tags:
        config["metadata"] = {"langfuse_tags": tags}
    return config


def model_tracing_kwargs() -> dict[str, Any]:
    """
    Deprecated no-op for ``init_chat_model``.

    Prefer :func:`invoke_tracing_config` on graph/chain ``invoke``. Attaching
    Langfuse callbacks at model construction opens a separate root trace per
    ``model.invoke`` and breaks agent-turn nesting.
    """
    return {}


def flush_tracing() -> None:
    """Flush pending Langfuse events (call in Lambda ``finally``)."""
    if not tracing_enabled():
        return
    from langfuse import get_client

    get_client().flush()
