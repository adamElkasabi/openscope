"""Enforce inward imports for the migrated shared kernel without legacy exemptions."""

import ast
import importlib.util
from pathlib import Path


def test_shared_kernel_imports_only_standard_library_or_itself() -> None:
    spec = importlib.util.find_spec("openscope.shared")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    import sys

    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert not node.level, f"Use explicit kernel imports: {path}:{node.lineno}"
                modules = [node.module or ""]
            else:
                continue
            for module in modules:
                assert (
                    module.startswith("openscope.shared.")
                    or module in {"openscope.shared"}
                    or module.split(".")[0] in sys.stdlib_module_names
                ), (path, module)
        assert not any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"open", "__import__", "eval", "exec"}
            for node in ast.walk(tree)
        ), f"No filesystem/dynamic-loader escape hatch in kernel: {path}"
