"""Step registry: validates step config at save time and builds steps at run time.

A pipeline definition is a list of nodes::

    [{"id": "step1", "type": "http_request", "config": {...}},
     {"id": "step2", "type": "transform", "config": {"mapping": {...}}}]

The registry owns validation: an invalid definition is rejected by the API
before it is persisted as a PipelineVersion, and again by the worker before
execution. Validation here is pure and unit-testable.
"""

from __future__ import annotations

import re
from typing import Any

from app.steps.base import Step
from app.steps.http_request import HttpRequestStep
from app.steps.transform import TransformStep
from app.steps.webhook_out import WebhookOutStep
from app.steps.email_send import EmailSendStep
from app.steps.llm_extract import LLMExtractStep

STEP_TYPES = {
    "http_request": HttpRequestStep,
    "transform": TransformStep,
    "webhook_out": WebhookOutStep,
    "email_send": EmailSendStep,
    "llm_extract": LLMExtractStep,
}


class StepValidationError(Exception):
    """Raised when a step config is invalid."""


_SECRETS_PATTERN = re.compile(r"\{\{secrets\.\w+\}\}")


def _has_secrets_outside_credential(config: Any) -> bool:
    """Return True if config contains {{secrets.xxx}} outside a credential field.

    The only place {{secrets.xxx}} is allowed is as the value of a
    ``credential`` key in a node config.  Every other occurrence must be
    rejected at definition‑save time.
    """

    def _walk(obj: Any) -> bool:
        if isinstance(obj, str):
            if _SECRETS_PATTERN.search(obj):
                return True
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k == "credential":
                    continue
                if _walk(v):
                    return True
        if isinstance(obj, list):
            for item in obj:
                if _walk(item):
                    return True
        return False

    return _walk(config)


def validate_no_secrets_outside_credential(
    definition: dict[str, Any] | list[dict[str, Any]],
) -> None:
    """Reject ``{{secrets.xxx}}`` anywhere outside a step's ``credential`` field."""
    nodes = definition.get("nodes", []) if isinstance(definition, dict) else definition
    if not isinstance(nodes, list):
        return
    for node in nodes:
        if not isinstance(node, dict):
            continue
        node_id = node.get("id", "<unknown>")
        config = node.get("config")
        if isinstance(config, dict) and _has_secrets_outside_credential(config):
            raise StepValidationError(
                f"node {node_id!r}: {{secrets.xxx}} is only allowed inside a step's "
                "``credential`` field, not in config"
            )


def validate_definition(definition: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate a pipeline definition; return it unchanged on success."""
    if not isinstance(definition, list):
        raise StepValidationError("definition must be a list of nodes")
    # Empty definitions are allowed (e.g., initial version created by create_pipeline)
    if not definition:
        return definition

    seen_ids: set[str] = set()
    for node in definition:
        if not isinstance(node, dict):
            raise StepValidationError("each node must be an object")
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id:
            raise StepValidationError("node.id must be a non-empty string")
        if node_id in seen_ids:
            raise StepValidationError(f"duplicate node id: {node_id!r}")
        seen_ids.add(node_id)

        node_type = node.get("type")
        if node_type not in STEP_TYPES:
            raise StepValidationError(
                f"unknown step type {node_type!r}; allowed: {sorted(STEP_TYPES)}"
            )
        config = node.get("config")
        if not isinstance(config, dict):
            raise StepValidationError(f"node {node_id!r}: config must be an object")
        # ── secrets.xxx validation ──────────────────────────────────────
        # {{secrets.xxx}} is only allowed as the value of node config's
        # ``credential`` key.  Any other occurrence must be rejected.
        if _has_secrets_outside_credential(config):
            raise StepValidationError(
                f"node {node_id!r}: {{secrets.xxx}} is only allowed inside a step's "
                "``credential`` field, not in config"
            )
        # ─────────────────────────────────────────────────────────────────
        try:
            STEP_TYPES[node_type].validate_config(config)
        except ValueError as e:
            raise StepValidationError(f"node {node_id!r}: {e}")

    return definition


def build_steps(definition: list[dict[str, Any]]) -> dict[str, Step]:
    """Build a {node_id: Step} map from a validated definition."""
    validate_definition(definition)
    steps: dict[str, Step] = {}
    for node in definition:
        steps[node["id"]] = STEP_TYPES[node["type"]](node["config"])
    return steps


def step_types() -> list[str]:
    return sorted(STEP_TYPES)
