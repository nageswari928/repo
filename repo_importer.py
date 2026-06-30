import ast
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path
from urllib.parse import quote
from typing import Any, Dict

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".pytest_cache",
    "dist",
    "build",
}


class MethodCounter(ast.NodeVisitor):
    def __init__(self) -> None:
        self.classes: list[Dict[str, Any]] = []
        self.methods: list[Dict[str, Any]] = []
        self._class_stack: list[Dict[str, Any]] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        class_details: Dict[str, Any] = {
            "name": node.name,
            "start_line": node.lineno,
            "end_line": node.end_lineno or node.lineno,
            "methods": [],
        }
        self._class_stack.append(class_details)
        self.classes.append(class_details)

        for child in node.body:
            self.visit(child)

        self._class_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        if self._class_stack:
            method_details = {
                "name": node.name,
                "start_line": node.lineno,
                "end_line": node.end_lineno or node.lineno,
                "class_name": self._class_stack[-1]["name"],
                "is_async": False,
            }
            self._class_stack[-1]["methods"].append(method_details)
            self.methods.append(method_details)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        if self._class_stack:
            method_details = {
                "name": node.name,
                "start_line": node.lineno,
                "end_line": node.end_lineno or node.lineno,
                "class_name": self._class_stack[-1]["name"],
                "is_async": True,
            }
            self._class_stack[-1]["methods"].append(method_details)
            self.methods.append(method_details)
        self.generic_visit(node)


def _analyze_source(source: str, filename: str) -> Dict[str, Any]:
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError:
        return {
            "class_count": 0,
            "method_count": 0,
            "classes": [],
            "methods": [],
        }

    counter = MethodCounter()
    counter.visit(tree)
    return {
        "class_count": len(counter.classes),
        "method_count": len(counter.methods),
        "classes": counter.classes,
        "methods": counter.methods,
    }


def _read_notebook_code(path: Path) -> str:
    try:
        notebook = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return ""

    code_cells: list[str] = []
    for cell in notebook.get("cells", []):
        if cell.get("cell_type") != "code":
            continue

        source = cell.get("source", "")
        if isinstance(source, list):
            code_cells.append("".join(source))
        elif isinstance(source, str):
            code_cells.append(source)

    return "\n\n".join(code_cells)


def _build_file_details(path: Path, root: Path) -> Dict[str, Any]:
    relative_path = path.relative_to(root)
    details: Dict[str, Any] = {
        "file_name": path.name,
        "file_path": str(relative_path),
        "extension": path.suffix,
        "class_count": 0,
        "method_count": 0,
        "classes": [],
        "methods": [],
    }

    if path.suffix == ".py":
        try:
            source = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return details

        analysis = _analyze_source(source, str(path))
        details.update(analysis)

    elif path.suffix == ".ipynb":
        source = _read_notebook_code(path)
        analysis = _analyze_source(source, str(path))
        details.update(analysis)

    return details


def _remove_path(path: Path) -> None:
    if not path.exists():
        return

    if path.is_dir():
        def _onerror(func: Any, p: str, exc_info: Any) -> None:
            if isinstance(exc_info[1], PermissionError):
                os.chmod(p, stat.S_IWRITE)
                func(p)
                return
            raise exc_info[1]

        shutil.rmtree(path, onerror=_onerror)
    else:
        path.unlink(missing_ok=True)


def clone_repository(
    remote_url: str,
    destination_dir: str,
    branch: str | None = None,
    pat: str | None = None,
) -> str:

    target = Path(destination_dir)

    if target.exists():
        _remove_path(target)

    target.parent.mkdir(parents=True, exist_ok=True)

    clone_url = remote_url

    if pat and remote_url.startswith("https://"):
        url_without_scheme = remote_url.replace("https://", "", 1)
        host_and_path = url_without_scheme.split("@", 1)[-1]
        clone_url = f"https://{quote(pat)}@{host_and_path}"

    command = ["git", "clone", "--depth", "1"]

    if branch:
        command.extend(["--branch", branch])

    command.extend([clone_url, str(target)])

    completed = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    print("Git clone stdout:")
    print(completed.stdout)

    print("Git clone stderr:")
    print(completed.stderr)

    if completed.returncode != 0:
        if target.exists():
            _remove_path(target)
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True
        )

    if completed.returncode != 0:
        raise RuntimeError(
            completed.stderr.strip()
            or completed.stdout.strip()
            or "Git clone failed"
        )

    return str(target)


def analyze_repository(root_dir: str) -> Dict[str, Any]:
    root = Path(root_dir)

    folders = 0
    files = 0
    classes = 0
    methods = 0
    file_details: list[Dict[str, Any]] = []

    for path in root.rglob("*"):
        try:
            rel_parts = path.relative_to(root).parts
        except ValueError:
            continue

        if any(part in IGNORED_DIRS for part in rel_parts):
            continue

        if path.is_dir():
            folders += 1

        elif path.is_file():
            files += 1
            details = _build_file_details(path, root)
            classes += details["class_count"]
            methods += details["method_count"]
            file_details.append(details)

    file_details.sort(key=lambda item: item["file_path"])

    return {
        "folders": folders,
        "files": files,
        "classes": classes,
        "methods": methods,
        "file_details": file_details,
    }
