import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_PARTS = {"api", "events"}


def imported_names(source):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield from (f"{node.module}.{alias.name}" for alias in node.names)


def violations(path, source):
    parts = Path(path).with_suffix("").parts
    owner = parts[2] if parts[:2] == ("app", "modules") else None
    for name in imported_names(source):
        target = name.split(".")
        if target[:2] != ["app", "modules"] or len(target) < 3:
            continue
        if parts[1] in {"core", "shared"}:
            yield f"{path} must not import {name}"
        elif owner and target[2] != owner:
            if len(target) < 4 or target[3] not in PUBLIC_PARTS:
                yield f"{path} must not import the private {name}"
        elif parts[-1] == "router" and "repository" in target:
            yield f"{path} must go through the service instead of {name}"


@pytest.mark.parametrize(
    "path,source",
    [
        ("app/core/security.py", "from app.modules.users import api"),
        ("app/shared/types.py", "import app.modules.users.api"),
        ("app/modules/cart/service.py", "from app.modules.users.models import User"),
        ("app/modules/cart/service.py", "from app.modules.users import repository"),
        ("app/modules/users/router.py", "from app.modules.users import repository"),
    ],
)
def test_checker_detects_violations(path, source):
    assert list(violations(path, source))


def test_checker_allows_public_interfaces():
    source = "from app.modules.users import api\nfrom app.modules.users.events import X"

    assert not list(violations("app/modules/cart/service.py", source))


def test_app_respects_module_boundaries():
    found = [
        violation
        for file in (ROOT / "app").rglob("*.py")
        for violation in violations(
            file.relative_to(ROOT).as_posix(), file.read_text()
        )
    ]

    assert found == []
