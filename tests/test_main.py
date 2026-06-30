import asyncio
import unittest
from unittest.mock import Mock, patch

from main import ImportRepoRequest, import_repo


class ImportRepoApiTests(unittest.TestCase):
    @patch("main.RepoDatabase")
    @patch("main.analyze_repository")
    @patch("main.clone_repository")
    @patch("main.fetch_repo")
    def test_import_repo_clones_analyzes_and_saves_summary(
        self,
        mock_fetch_repo,
        mock_clone_repository,
        mock_analyze_repository,
        mock_repo_database,
    ):
        mock_fetch_repo.return_value = {
            "name": "sample-repo",
            "remoteUrl": "https://dev.azure.com/org/project/_git/sample-repo",
            "defaultBranch": "refs/heads/main",
        }
        mock_clone_repository.return_value = "C:/tmp/imported/sample-repo"
        mock_analyze_repository.return_value = {
            "folders": 3,
            "files": 7,
            "classes": 1,
            "methods": 2,
            "file_details": [
                {
                    "file_name": "service.py",
                    "file_path": "src/service.py",
                    "extension": ".py",
                    "class_count": 1,
                    "method_count": 2,
                    "classes": [
                        {
                            "name": "Service",
                            "start_line": 1,
                            "end_line": 6,
                            "methods": [
                                {
                                    "name": "run",
                                    "start_line": 2,
                                    "end_line": 3,
                                    "class_name": "Service",
                                    "is_async": False,
                                }
                            ],
                        }
                    ],
                    "methods": [
                        {
                            "name": "run",
                            "start_line": 2,
                            "end_line": 3,
                            "class_name": "Service",
                            "is_async": False,
                        }
                    ],
                }
            ],
        }

        db = Mock()
        db.save_summary.side_effect = lambda payload: {**payload, "_id": "mongo-id"}
        mock_repo_database.return_value = db

        body = asyncio.run(
            import_repo(
                ImportRepoRequest(
                    repo_name="sample-repo",
                    organization="org",
                    project="project",
                    pat="secret-pat",
                    target_dir="C:/tmp/imported",
                )
            )
        )

        saved = body["saved"]

        self.assertEqual(body["message"], "Repository imported and analyzed")
        self.assertEqual(saved["repo_name"], "sample-repo")
        self.assertEqual(saved["analysis"]["folders"], 3)
        self.assertEqual(saved["analysis"]["files"], 7)
        self.assertEqual(saved["analysis"]["classes"], 1)
        self.assertEqual(saved["analysis"]["methods"], 2)
        self.assertEqual(saved["folders"], 3)
        self.assertEqual(saved["files"], 7)
        self.assertEqual(saved["classes"], 1)
        self.assertEqual(saved["methods"], 2)
        self.assertEqual(saved["file_details"][0]["file_name"], "service.py")

        mock_fetch_repo.assert_called_once_with("org", "project", "sample-repo", "secret-pat")
        mock_clone_repository.assert_called_once_with(
            "https://dev.azure.com/org/project/_git/sample-repo",
            "C:\\tmp\\imported\\sample-repo",
            branch="main",
            pat="secret-pat",
        )
        mock_analyze_repository.assert_called_once_with("C:/tmp/imported/sample-repo")
        db.save_summary.assert_called_once()
        saved_payload = db.save_summary.call_args.args[0]
        self.assertEqual(saved_payload["message"], "Repository imported and analyzed")
        self.assertEqual(saved_payload["saved"]["repo_name"], "sample-repo")
        self.assertEqual(saved_payload["saved"]["analysis"]["folders"], 3)


if __name__ == "__main__":
    unittest.main()
