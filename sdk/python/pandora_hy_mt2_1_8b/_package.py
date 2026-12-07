"""Model package validation and host SoC target selection (no SHA256 at load time)."""
from __future__ import annotations

import json
import os
from pathlib import Path

_SUPPORTED_TARGETS = {
    ("qcs8550", "2.48"),
    ("qcs9075", "2.48"),
    ("qcs8625", "2.48"),
    ("qcs8275", "2.48"),
}

_SOC_ID_MAP = {
    "603": "qcs8550",
    "702": "qcs8625",
    "675": "qcs8275",
    "676": "qcs9075",
}


def detect_host_soc() -> str | None:
    try:
        raw = Path("/sys/devices/soc0/soc_id").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not raw:
        return None
    return _SOC_ID_MAP.get(raw, f"soc_id_{raw}")


def _path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or "\0" in relative or "\\" in relative:
        raise ValueError("Invalid resource path")
    p = Path(relative)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("Resource path escapes model directory")
    resolved = (root / p).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError("Resource path escapes model directory") from exc
    return resolved


def _file(path: Path) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError("Missing or empty model resource: " + str(path))


def validate_model_package(directory: str | os.PathLike) -> dict:
    root = Path(directory).resolve()
    manifest = _path(root, "models.json")
    if not manifest.is_file():
        raise ValueError("Missing models.json in " + str(root))
    if manifest.stat().st_size > 1024 * 1024:
        raise ValueError("models.json exceeds size limit")
    doc = json.loads(manifest.read_text(encoding="utf-8"))
    if type(doc.get("format_version")) is not int or doc["format_version"] != 2 or doc.get("model") != "Hy-MT2-1.8B":
        raise ValueError("Unsupported models.json format/model")
    resources = doc["resources"]
    prefix_config = resources["prefix"]
    if not isinstance(prefix_config, dict) or not {"path", "tokens"} <= prefix_config.keys():
        raise ValueError("Prefix requires a path and token IDs")
    prefix = _path(root, prefix_config["path"])
    template = doc.get("chat_template")
    bos = template.get("bos") if isinstance(template, dict) else None
    if not isinstance(bos, str) or not bos or "\0" in bos:
        raise ValueError("Invalid chat template BOS")
    tokenizer = _path(root, resources["tokenizer"])
    lut = resources["embedding"]
    if lut["dtype"] != "float32-le" or lut["layout"] != "row-major" or lut["shape"] != [120818, 2048]:
        raise ValueError("Invalid embedding layout")
    tokens = prefix_config["tokens"]
    if not isinstance(tokens, list) or not tokens or any(
        type(token) is not int or not 0 <= token < lut["shape"][0] for token in tokens
    ):
        raise ValueError("Invalid prefix token IDs")
    embedding = _path(root, lut["path"])
    for path in (prefix, tokenizer, embedding):
        _file(path)
    if prefix.suffix != ".qnn-htp" or prefix.stat().st_size != 32784:
        raise ValueError("Invalid original prefix")
    if tokenizer.stat().st_size > 32 * 1024 * 1024 or embedding.stat().st_size != 989741056:
        raise ValueError("Invalid tokenizer or embedding size")

    identities: set[tuple[str, str]] = set()
    complete: dict[str, list[Path]] = {}
    incomplete: list[str] = []
    targets = doc["targets"]
    if not isinstance(targets, list) or not 1 <= len(targets) <= 32:
        raise ValueError("Invalid model targets")
    for target in targets:
        identity = (target["soc"], target["qnn_version"])
        if identity not in _SUPPORTED_TARGETS or identity in identities:
            raise ValueError("Unsupported or duplicate HY Multi-CL target")
        identities.add(identity)
        folder = _path(root, target["directory"])
        files = target["files"]
        if set(files) != {"language_model"}:
            raise ValueError("Unexpected protected resource role")
        shards = files["language_model"]
        if not isinstance(shards, list) or len(shards) != 2:
            raise ValueError("Expected two ordered language-model shards")
        paths = [_path(root, value) for value in shards]
        if len(set(paths + [prefix, tokenizer, embedding])) != 5 or any(folder != p.parent or p.suffix != ".aidem" for p in paths):
            raise ValueError("Duplicate resource or non-flat AIDEM graph")
        missing = [p.relative_to(root).as_posix() for p in paths if not p.is_file() or p.stat().st_size == 0]
        if missing:
            incomplete.append(f"{identity[0]}: {', '.join(missing)}")
        else:
            complete[identity[0]] = paths

    host_soc = detect_host_soc()
    if not complete:
        raise ValueError(
            f"No complete local target (host SoC: {host_soc or 'unknown'}). Missing: " + "; ".join(incomplete)
        )
    if host_soc is not None:
        if host_soc in complete:
            return doc
        if host_soc == "qcs8275" and "qcs8625" in complete:
            return doc
        raise ValueError(
            f"No target for host SoC '{host_soc}'; found complete targets: {', '.join(sorted(complete))}"
        )
    return doc


def resolve_model_dir(model_dir=None, *, default_container=None) -> Path:
    explicit = model_dir if model_dir is not None else os.environ.get("HY_MT2_MODELS")
    if explicit is None and default_container is None:
        raise ValueError("Installed SDK requires an explicit model package root")
    if explicit is not None and not os.fspath(explicit).strip():
        raise ValueError("Explicit model path is empty")
    base = Path(explicit if explicit is not None else default_container).expanduser().resolve()
    if (base / "models.json").is_file():
        root = base
    elif explicit is not None:
        raise ValueError("Explicit model root must contain models.json")
    else:
        candidates = sorted(p for p in base.glob("*") if p.is_dir() and (p / "models.json").is_file())
        if len(candidates) != 1:
            raise ValueError("Choose one model package explicitly; found " + str(len(candidates)))
        root = candidates[0].resolve()
    validate_model_package(root)
    return root
