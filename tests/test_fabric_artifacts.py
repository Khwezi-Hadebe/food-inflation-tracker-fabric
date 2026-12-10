"""Static checks on the Fabric notebooks and DAX files, which cannot run outside Fabric."""

from __future__ import annotations

import ast
import importlib
import json
import re
from pathlib import Path

import pytest

FABRIC = Path(__file__).parents[1] / "fabric"
NOTEBOOKS = sorted(FABRIC.glob("notebooks/*.Notebook/notebook-content.py"))


def test_all_notebooks_present() -> None:
    names = [p.parent.name.removesuffix(".Notebook") for p in NOTEBOOKS]
    assert names == [
        "nb_00_run_all",
        "nb_01_ingest_raw",
        "nb_02_bronze",
        "nb_03_silver",
        "nb_04_gold_forecast",
    ]


@pytest.mark.parametrize("notebook", NOTEBOOKS, ids=lambda p: p.parent.name)
def test_notebook_is_valid_python_and_imports_exist(notebook: Path) -> None:
    source = notebook.read_text()
    assert source.startswith("# Fabric notebook source")
    tree = ast.parse(source)  # fails on syntax errors
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.startswith("food_inflation")
        ):
            module = importlib.import_module(node.module)
            for alias in node.names:
                assert hasattr(module, alias.name), f"{node.module}.{alias.name} missing"


@pytest.mark.parametrize("notebook", NOTEBOOKS, ids=lambda p: p.parent.name)
def test_notebook_platform_file(notebook: Path) -> None:
    platform = json.loads((notebook.parent / ".platform").read_text())
    assert platform["metadata"]["type"] == "Notebook"
    assert platform["metadata"]["displayName"] == notebook.parent.name.removesuffix(".Notebook")


def test_dax_measure_references_are_defined() -> None:
    dax = (FABRIC / "semantic_model/measures.dax").read_text()
    code = "\n".join(line for line in dax.splitlines() if not line.lstrip().startswith("//"))
    defined = set(re.findall(r"^([A-Za-z][^=\n]*?) =\s*$", code, flags=re.M))
    # Bare [Name] references (not 'Table'[column]) must be measures defined in the file.
    referenced = set(re.findall(r"(?<!')\[([^\]]+)\]", code))
    columns = set(re.findall(r"'[^']+'\[([^\]]+)\]", code))
    missing = referenced - defined - columns
    assert not missing, f"Undefined measures referenced: {sorted(missing)}"
    assert len(defined) >= 30


def test_run_all_references_existing_notebooks() -> None:
    run_all = (FABRIC / "notebooks/nb_00_run_all.Notebook/notebook-content.py").read_text()
    referenced = set(re.findall(r'"path": "(nb_\w+)"', run_all))
    existing = {p.parent.name.removesuffix(".Notebook") for p in NOTEBOOKS}
    assert referenced and referenced <= existing
