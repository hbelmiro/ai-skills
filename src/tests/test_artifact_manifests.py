"""Validate the repo's own artifact manifests.

Walks skills/, prompts/, workflows/, and memories/, parses each
artifact.json, and asserts that metadata.name matches the directory,
entrypoints and spec.files resolve to real files, and OCI dependencies
resolve to valid artifact directories with matching versions — and that
the full dependency graph is acyclic and installable in dependency
order.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from install import (
    _ARTIFACT_DIR_NAMES,
    _find_artifact_dir,
    _global_install_order,
    _read_artifact_name,
    _read_artifact_version,
    _read_dependencies,
    _validate_skill_name,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_MANIFESTS = sorted(
    artifact_dir / "artifact.json"
    for dir_name in _ARTIFACT_DIR_NAMES
    if (_REPO_ROOT / dir_name).is_dir()
    for artifact_dir in (_REPO_ROOT / dir_name).iterdir()
    if artifact_dir.is_dir() and (artifact_dir / "artifact.json").is_file()
)


@pytest.mark.parametrize(
    "manifest", _MANIFESTS, ids=lambda m: str(m.relative_to(_REPO_ROOT))
)
def test_artifact_manifest_is_valid(manifest: Path) -> None:
    artifact_dir = manifest.parent

    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        kind = data["kind"]
        spec = data["spec"]
        entrypoint = spec["entrypoint"]
        files = spec["files"]
    except KeyError:
        pytest.fail(f"invalid manifest: {manifest}")
    except TypeError:
        pytest.fail(f"invalid manifest: {manifest}")
    except json.JSONDecodeError:
        pytest.fail(f"invalid JSON in {manifest}")
    assert isinstance(kind, str) and kind in (
        "Skill",
        "Prompt",
        "Workflow",
        "Memory",
    ), f"invalid kind: {kind!r}"
    assert isinstance(entrypoint, str), f"entrypoint must be a string: {entrypoint!r}"
    assert isinstance(files, list), f"spec.files must be a list: {files!r}"
    assert not Path(entrypoint).is_absolute(), (
        f"entrypoint must be relative: {entrypoint}"
    )
    assert ".." not in Path(entrypoint).parts, (
        f"entrypoint must not traverse: {entrypoint}"
    )
    assert (artifact_dir / entrypoint).is_file(), f"entrypoint missing: {entrypoint}"

    for file_name in files:
        assert isinstance(file_name, str), (
            f"spec.files entry must be a string: {file_name!r}"
        )
        assert not Path(file_name).is_absolute(), (
            f"spec.files entry must be relative: {file_name}"
        )
        assert ".." not in Path(file_name).parts, (
            f"spec.files entry must not traverse: {file_name}"
        )
        assert (artifact_dir / file_name).is_file(), f"spec.files missing: {file_name}"

    artifact_roots = [_REPO_ROOT / d for d in _ARTIFACT_DIR_NAMES]
    try:
        dependencies = _read_dependencies(artifact_dir)
        artifact_name = _read_artifact_name(artifact_dir)
        artifact_version = _read_artifact_version(artifact_dir)
        _validate_skill_name(artifact_name)
    except SystemExit:
        pytest.fail(f"invalid manifest: {manifest}")
    raw_version = data.get("metadata", {}).get("version")
    assert isinstance(raw_version, str) and raw_version, (
        f"metadata.version must be a non-empty string: {manifest}"
    )
    assert artifact_version == raw_version, f"unexpected version: {manifest}"
    assert artifact_name == artifact_dir.name, (
        f"metadata.name {artifact_name} != directory name {artifact_dir.name}"
    )
    for dep in dependencies:
        repository = dep["repository"]
        try:
            _validate_skill_name(repository)
            dep_dir = _find_artifact_dir(repository, artifact_roots)
            dep_version = _read_artifact_version(dep_dir)
        except SystemExit:
            pytest.fail(f"invalid dependency: {repository}")
        assert dep_version == dep["tag"], (
            f"dependency {repository}: tag {dep['tag']} != version {dep_version}"
        )


def test_dependency_graph_is_acyclic_and_installable() -> None:
    artifact_roots = [_REPO_ROOT / d for d in _ARTIFACT_DIR_NAMES]
    try:
        ordered = _global_install_order(artifact_roots)
    except SystemExit:
        pytest.fail("dependency cycle or unresolvable dependency")
    assert ordered, "empty install order — repo layout changed?"


def test_manifests_exist_for_every_artifact_dir() -> None:
    missing: list[Path] = []
    for dir_name in _ARTIFACT_DIR_NAMES:
        base = _REPO_ROOT / dir_name
        if not base.is_dir():
            continue
        for artifact_dir in sorted(p for p in base.iterdir() if p.is_dir()):
            if not (artifact_dir / "artifact.json").is_file():
                missing.append(artifact_dir)
    assert not missing, f"artifact dirs without artifact.json: {missing}"


def test_artifact_names_unique_across_roots() -> None:
    names: dict[str, Path] = {}
    duplicates: list[tuple[str, Path, Path]] = []
    for manifest in _MANIFESTS:
        artifact_dir = manifest.parent
        try:
            name = _read_artifact_name(artifact_dir)
        except SystemExit:
            pytest.fail(f"invalid manifest: {manifest}")
        if name in names:
            duplicates.append((name, names[name], artifact_dir))
        else:
            names[name] = artifact_dir
    assert not duplicates, f"duplicate artifact names across roots: {duplicates}"


def test_no_empty_manifest_collection() -> None:
    assert _MANIFESTS, "no artifact manifests found — repo layout changed?"
