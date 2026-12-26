"""Keep the known Pillow ImageMath vulnerability outside the app's attack surface.

Pillow <= 13.0.0 has a crash in ImageMath integer division/modulo for crafted
mode-I TIFF images. The application uses Pillow's image primitives but must
not import or dynamically load PIL.ImageMath. Remove this guard only after the
patched upstream release is installed and the dependency audit is clean.
"""
from __future__ import annotations

import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1] / "app"


def _is_imagemath_module(name: str) -> bool:
    return name == "PIL.ImageMath" or name.startswith("PIL.ImageMath.")


def test_production_backend_does_not_load_pillow_imagemath() -> None:
    violations: list[str] = []

    for source_path in sorted(APP_ROOT.rglob("*.py")):
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(_is_imagemath_module(alias.name) for alias in node.names):
                    violations.append(f"{source_path.relative_to(APP_ROOT)}:{node.lineno}: import")
            elif isinstance(node, ast.ImportFrom):
                if _is_imagemath_module(node.module or "") or (
                    node.module == "PIL"
                    and any(alias.name == "ImageMath" for alias in node.names)
                ):
                    violations.append(f"{source_path.relative_to(APP_ROOT)}:{node.lineno}: from-import")
            elif isinstance(node, ast.Call):
                function = node.func
                is_dynamic_import = (
                    isinstance(function, ast.Name) and function.id == "__import__"
                ) or (
                    isinstance(function, ast.Attribute)
                    and function.attr == "import_module"
                )
                if is_dynamic_import and node.args:
                    module_arg = node.args[0]
                    if isinstance(module_arg, ast.Constant) and isinstance(module_arg.value, str):
                        if _is_imagemath_module(module_arg.value):
                            violations.append(
                                f"{source_path.relative_to(APP_ROOT)}:{node.lineno}: dynamic import"
                            )

    assert not violations, (
        "Pillow ImageMath must not be loaded by production backend code while "
        "the installed Pillow release is vulnerable: " + ", ".join(violations)
    )
