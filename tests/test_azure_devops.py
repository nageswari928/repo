import unittest
from unittest.mock import Mock, patch

from azure_devops import fetch_repo


class FetchRepoTests(unittest.TestCase):
    @patch("azure_devops.requests.get")
    def test_fetch_repo_returns_matching_repository(self, mock_get):
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "value": [
                {
                    "name": "sample-repo",
                    "id": "repo-123",
                    "webUrl": "https://example.visualstudio.com/sample-repo",
                    "remoteUrl": "https://example.visualstudio.com/sample-repo/_git/sample-repo",
                    "defaultBranch": "refs/heads/main",
                }
            ]
        }
        mock_get.return_value = mock_response

        repo = fetch_repo("my-org", "my-project", "sample-repo", "secret-pat")

        self.assertEqual(repo["name"], "sample-repo")
        self.assertEqual(repo["id"], "repo-123")
        self.assertEqual(repo["defaultBranch"], "refs/heads/main")

    def test_fetch_repo_requires_repo_name(self):
        with self.assertRaises(ValueError):
            fetch_repo("my-org", "my-project", "", "secret-pat")


if __name__ == "__main__":
    unittest.main()
