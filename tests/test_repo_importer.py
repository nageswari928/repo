import tempfile
import textwrap
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from repo_importer import analyze_repository, clone_repository


class AnalyzeRepositoryTests(unittest.TestCase):
    def test_analyze_repository_counts_folders_files_and_methods(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "src" / "module").mkdir(parents=True, exist_ok=True)
            (root / "src" / "README.md").write_text("hello", encoding="utf-8")
            (root / "src" / "module" / "service.py").write_text(
                textwrap.dedent(
                    """
                    import os

                    class Service:
                        def run(self):
                            return 1

                        async def ping(self):
                            return 2
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            summary = analyze_repository(str(root))

            self.assertEqual(summary["folders"], 2)
            self.assertEqual(summary["files"], 2)
            self.assertEqual(summary["classes"], 1)
            self.assertEqual(summary["methods"], 2)
            service_details = next(
                item for item in summary["file_details"]
                if item["file_path"] == str(Path("src") / "module" / "service.py")
            )
            self.assertEqual(service_details["class_count"], 1)
            self.assertEqual(service_details["method_count"], 2)
            self.assertEqual(service_details["classes"][0]["name"], "Service")
            self.assertEqual(service_details["classes"][0]["start_line"], 3)
            self.assertEqual(service_details["classes"][0]["end_line"], 8)
            self.assertEqual(service_details["methods"][0]["name"], "run")
            self.assertEqual(service_details["methods"][0]["start_line"], 4)
            self.assertEqual(service_details["methods"][0]["end_line"], 5)
            self.assertEqual(service_details["methods"][1]["name"], "ping")
            self.assertEqual(service_details["methods"][1]["start_line"], 7)
            self.assertEqual(service_details["methods"][1]["end_line"], 8)

    def test_analyze_repository_counts_methods_inside_notebooks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            notebook = {
                "cells": [
                    {
                        "cell_type": "markdown",
                        "source": ["# Notes"],
                    },
                    {
                        "cell_type": "code",
                        "source": [
                            "class NotebookService:\n",
                            "    def run(self):\n",
                            "        return 1\n",
                            "\n",
                            "    async def ping(self):\n",
                            "        return 2\n",
                        ],
                    },
                ]
            }
            (root / "analysis.ipynb").write_text(json.dumps(notebook), encoding="utf-8")

            summary = analyze_repository(str(root))

            self.assertEqual(summary["folders"], 0)
            self.assertEqual(summary["files"], 1)
            self.assertEqual(summary["classes"], 1)
            self.assertEqual(summary["methods"], 2)
            self.assertEqual(summary["file_details"][0]["file_name"], "analysis.ipynb")
            self.assertEqual(summary["file_details"][0]["class_count"], 1)
            self.assertEqual(summary["file_details"][0]["method_count"], 2)
            self.assertEqual(summary["file_details"][0]["classes"][0]["name"], "NotebookService")

    @patch("repo_importer.subprocess.run")
    def test_clone_repository_replaces_existing_empty_directory(self, mock_run):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir) / "repo"
            target.mkdir(parents=True, exist_ok=True)
            mock_run.return_value = type("Completed", (), {"returncode": 0, "stdout": "", "stderr": ""})()

            clone_repository("https://example.com/repo.git", str(target))

            self.assertTrue(mock_run.called)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
