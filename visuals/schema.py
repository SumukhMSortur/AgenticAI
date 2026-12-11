"""Validation and deterministic fallback schemas for LearnLens visuals."""

from __future__ import annotations

import json
from typing import Any


MAX_NODES = 12


def _plain_text(value: Any) -> str:
    """Normalize model values so objects are not rendered as Python reprs."""
    if isinstance(value, dict):
        name = next((
            str(value[key]).strip()
            for key in ("name", "label", "title", "term", "concept")
            if value.get(key) not in (None, "")
        ), "")
        detail = next((
            str(value[key]).strip()
            for key in ("definition", "description", "text", "value")
            if value.get(key) not in (None, "")
        ), "")
        if name and detail:
            return f"{name}: {detail}"
        return name or detail or ""
    if isinstance(value, list):
        return "; ".join(
            text for item in value if (text := _plain_text(item))
        )
    return str(value).strip() if value is not None else ""


def validate_nodes_edges(data: dict[str, Any]) -> dict[str, Any]:
    nodes = data.get("nodes")
    edges = data.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise ValueError("A concept map needs nodes and edges arrays.")

    clean_nodes = []
    clean_edges = []
    for node in nodes[:MAX_NODES]:
        if not isinstance(node, dict):
            continue
        node_id = str(node.get("id", "")).strip()
        label = _plain_text(node.get("label", ""))
        if not node_id or not label:
            continue
        clean_nodes.append({
            "id": node_id[:40],
            "label": label[:48],
            "group": _plain_text(node.get("group", "Core"))[:24],
        })

    node_ids = {node["id"] for node in clean_nodes}
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        source = str(edge.get("source", "")).strip()
        target = str(edge.get("target", "")).strip()
        if source not in node_ids or target not in node_ids:
            continue
        clean_edges.append({
            "source": source,
            "target": target,
            "label": _plain_text(edge.get("label", ""))[:28],
        })

    if not clean_nodes:
        raise ValueError("The visual has no valid nodes.")
    return {"nodes": clean_nodes, "edges": clean_edges[:MAX_NODES]}


def validate_flowchart(data: dict[str, Any]) -> dict[str, Any]:
    steps = data.get("steps")
    if not isinstance(steps, list):
        raise ValueError("A flowchart needs a steps array.")
    clean_steps = []
    for step in steps[:MAX_NODES]:
        if not isinstance(step, dict):
            continue
        label = _plain_text(step.get("label", ""))
        if not label:
            continue
        shape = str(step.get("shape", "process")).lower()
        if shape not in {"start", "process", "decision", "end"}:
            shape = "process"
        clean_steps.append({
            "label": label[:60],
            "shape": shape,
            "decision": _plain_text(step.get("decision", ""))[:40],
        })
    if not clean_steps:
        raise ValueError("The flowchart has no valid steps.")
    return {"steps": clean_steps}


def validate_revision(data: dict[str, Any]) -> dict[str, Any]:
    clean = {
        "topic": _plain_text(data.get("topic", "Revision"))[:80] or "Revision",
        "definitions": [],
        "rule": _plain_text(data.get("rule", ""))[:160],
        "remember": [],
        "example": _plain_text(data.get("example", ""))[:240],
    }
    if isinstance(data.get("definitions"), list):
        clean["definitions"] = [
            _plain_text(item)[:160]
            for item in data["definitions"][:6]
            if _plain_text(item)
        ]
    if isinstance(data.get("remember"), list):
        clean["remember"] = [
            _plain_text(item)[:160]
            for item in data["remember"][:3]
            if _plain_text(item)
        ]
    return clean


def validate_storyboard(data: dict[str, Any]) -> dict[str, Any]:
    scenes = data.get("scenes")
    if not isinstance(scenes, list):
        raise ValueError("A storyboard needs a scenes array.")
    clean_scenes = []
    for scene in scenes[:12]:
        if not isinstance(scene, dict):
            continue
        script = _plain_text(scene.get("script", ""))
        visual = _plain_text(scene.get("visual", ""))
        if script or visual:
            clean_scenes.append({
                "script": script[:180],
                "visual": visual[:140],
            })
    if not clean_scenes:
        raise ValueError("The storyboard has no valid scenes.")
    return {"scenes": clean_scenes}


def repair_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        text = text[start:end + 1]
    return json.loads(text)
