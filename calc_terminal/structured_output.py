"""
CAT Structured Output Extractor & Schema Validator.

Supports JSON and XML extraction, schema validation without external heavy
dependencies, and bounded repair/retry loops for reliable structured outputs.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from typing import Any, Callable, Dict, List, Optional, Tuple


def extract_json(raw: str) -> Tuple[Optional[Any], Optional[str]]:
    text = (raw or "").strip()
    if not text:
        return None, "Empty response"

    fenced = re.search(r"```(?:json)?\s*\n(.*?)```", text, re.S | re.I)
    if fenced:
        candidate = fenced.group(1).strip()
        try:
            return json.loads(candidate), None
        except Exception:
            pass

    try:
        return json.loads(text), None
    except Exception:
        pass

    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = text.find(open_ch)
        if start == -1:
            continue
        depth = 0
        in_str = False
        esc = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if esc:
                esc = False
                continue
            if ch == "\\" and in_str:
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str:
                if ch == open_ch:
                    depth += 1
                elif ch == close_ch:
                    depth -= 1
                    if depth == 0:
                        frag = text[start:idx + 1]
                        try:
                            return json.loads(frag), None
                        except Exception as exc:
                            return None, f"Invalid JSON fragment: {exc}"
    return None, "No valid JSON found"


def _xml_to_dict(elem: ET.Element) -> Any:
    children = list(elem)
    if not children:
        txt = (elem.text or "").strip()
        if elem.attrib:
            out: Dict[str, Any] = dict(elem.attrib)
            if txt:
                out["_text"] = txt
            return out
        return txt
    res: Dict[str, Any] = dict(elem.attrib)
    for child in children:
        val = _xml_to_dict(child)
        tag = child.tag
        if tag in res:
            if not isinstance(res[tag], list):
                res[tag] = [res[tag]]
            res[tag].append(val)
        else:
            res[tag] = val
    return res


def extract_xml(raw: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    text = (raw or "").strip()
    if not text:
        return None, "Empty XML response"
    fenced = re.search(r"```(?:xml)?\s*\n(.*?)```", text, re.S | re.I)
    if fenced:
        text = fenced.group(1).strip()
    else:
        try:
            root = ET.fromstring(text)
            return {root.tag: _xml_to_dict(root)}, None
        except ET.ParseError:
            m = re.search(r"<([A-Za-z_][\w:-]*)\b[^>]*>.*?</\1\s*>", text, re.S)
            if m:
                text = m.group(0)
    try:
        root = ET.fromstring(text)
        return {root.tag: _xml_to_dict(root)}, None
    except ET.ParseError as exc:
        return None, f"Invalid XML: {exc}"


_TYPE_MAP = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "null": type(None),
}


def validate_json_schema(data: Any, schema: Dict[str, Any], path: str = "$") -> Tuple[bool, List[str]]:
    """Validate `data` against a practical subset of JSON Schema Draft-7+."""
    errors: List[str] = []
    if not isinstance(schema, dict):
        return True, errors

    expected_type = schema.get("type")
    if expected_type:
        allowed_types = expected_type if isinstance(expected_type, list) else [expected_type]
        matched = False
        for t in allowed_types:
            py_t = _TYPE_MAP.get(t)
            if py_t is None:
                matched = True
            elif t == "integer":
                matched = isinstance(data, int) and not isinstance(data, bool)
            elif t == "number":
                matched = isinstance(data, (int, float)) and not isinstance(data, bool)
            elif isinstance(data, py_t):
                matched = True
            if matched:
                break
        if not matched:
            errors.append(f"{path}: expected type {expected_type}, got {type(data).__name__}")
            return False, errors

    if "enum" in schema and data not in schema["enum"]:
        errors.append(f"{path}: value {data!r} not in enum {schema['enum']!r}")

    if isinstance(data, (int, float)) and not isinstance(data, bool):
        if "minimum" in schema and data < schema["minimum"]:
            errors.append(f"{path}: {data} < minimum {schema['minimum']}")
        if "maximum" in schema and data > schema["maximum"]:
            errors.append(f"{path}: {data} > maximum {schema['maximum']}")

    if isinstance(data, str):
        if "minLength" in schema and len(data) < int(schema["minLength"]):
            errors.append(f"{path}: string length {len(data)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(data) > int(schema["maxLength"]):
            errors.append(f"{path}: string length {len(data)} > maxLength {schema['maxLength']}")

    if isinstance(data, dict):
        for req_k in schema.get("required", []) or []:
            if req_k not in data:
                errors.append(f"{path}: missing required key '{req_k}'")
        props = schema.get("properties", {}) or {}
        for k, v in data.items():
            if k in props:
                _ok, sub_errs = validate_json_schema(v, props[k], path=f"{path}.{k}")
                errors.extend(sub_errs)
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: unexpected additional property '{k}'")

    if isinstance(data, list) and "items" in schema and isinstance(schema["items"], dict):
        for idx, item in enumerate(data):
            _ok, sub_errs = validate_json_schema(item, schema["items"], path=f"{path}[{idx}]")
            errors.extend(sub_errs)

    return len(errors) == 0, errors


def request_structured_output(
    prompt: str,
    schema: Optional[Dict[str, Any]] = None,
    fmt: str = "json",
    query_fn: Optional[Callable[[str, str], str]] = None,
    max_retries: int = 2,
) -> Dict[str, Any]:
    """Query model for JSON/XML output, validate schema, and repair on malformed output."""
    if query_fn is None:
        from . import aicore
        query_fn = lambda p, sp: aicore.query_ai(p, system_prompt=sp)

    fmt_low = (fmt or "json").strip().lower()
    schema_hint = f"\nTarget JSON Schema:\n{json.dumps(schema, indent=2)}" if schema else ""
    sys_prompt = (
        f"Return ONLY valid {fmt_low.upper()} with no prose before or after.{schema_hint}"
    )

    last_err = ""
    raw = ""
    current_prompt = prompt
    for attempt in range(max(1, max_retries + 1)):
        raw = str(query_fn(current_prompt, sys_prompt) or "")
        if fmt_low == "xml":
            parsed, err = extract_xml(raw)
        else:
            parsed, err = extract_json(raw)
        if err is not None:
            last_err = err
        elif schema and fmt_low == "json":
            ok, v_errs = validate_json_schema(parsed, schema)
            if ok:
                return {"success": True, "format": fmt_low, "data": parsed, "attempts": attempt + 1, "raw": raw}
            last_err = "; ".join(v_errs)
        else:
            return {"success": True, "format": fmt_low, "data": parsed, "attempts": attempt + 1, "raw": raw}

        current_prompt = (
            f"Your previous {fmt_low.upper()} output failed validation: {last_err}.\n"
            f"Previous output:\n{raw[:1200]}\n\nOriginal request:\n{prompt}\n"
            f"Respond ONLY with valid corrected {fmt_low.upper()}."
        )

    return {
        "success": False,
        "format": fmt_low,
        "data": None,
        "error": last_err,
        "attempts": max_retries + 1,
        "raw": raw,
    }
