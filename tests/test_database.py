import unittest
from unittest.mock import Mock, patch

from database import RepoDatabase


class RepoDatabaseTests(unittest.TestCase):
    @patch("database.MongoClient")
    def test_save_summary_creates_collection_then_inserts(self, mock_client_cls):
        mock_collection = Mock()
        mock_collection.insert_one.return_value = type("Result", (), {"inserted_id": "abc"})()

        mock_db = Mock()
        mock_db.create_collection.return_value = mock_collection
        mock_db.__getitem__ = Mock(return_value=mock_collection)

        mock_admin = Mock()
        mock_admin.command.return_value = {"ok": 1}

        mock_client = Mock()
        mock_client.admin = mock_admin
        mock_client.__getitem__ = Mock(return_value=mock_db)
        mock_client_cls.return_value = mock_client

        repo_db = RepoDatabase(uri="mongodb://example", database="repo_db")
        payload = {"repo_name": "sample"}
        saved = repo_db.save_summary(payload)

        self.assertEqual(mock_db.create_collection.call_count, 2)
        mock_db.create_collection.assert_any_call("repo_analytics", check_exists=False)
        mock_collection.insert_one.assert_called_once_with(payload)
        self.assertEqual(saved["_id"], "abc")


if __name__ == "__main__":
    unittest.main()
