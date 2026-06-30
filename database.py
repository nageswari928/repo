import os
from typing import Any, Dict

from pymongo import MongoClient
from pymongo.errors import PyMongoError


class RepoDatabase:
    def __init__(self, uri: str | None = None, database: str | None = None) -> None:
        self.uri = uri or os.getenv("MONGO_URI", "mongodb://localhost:27017")
        self.database_name = database or os.getenv("DATABASE", "repo_db")
        self.client = MongoClient(self.uri, serverSelectionTimeoutMS=5000)
        self.database = self.client[self.database_name]

        try:
            self.client.admin.command("ping")
        except PyMongoError as exc:
            raise RuntimeError(f"Unable to connect to MongoDB at {self.uri}: {exc}") from exc

        self.database.create_collection("repo_analytics", check_exists=False)
        self.collection = self.database["repo_analytics"]

    def save_summary(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        print("Payload:", payload)
        self.database.create_collection("repo_analytics", check_exists=False)
        self.collection = self.database["repo_analytics"]
        result = self.collection.insert_one(payload)
        print("Inserted ID:", result.inserted_id)
        payload["_id"] = str(result.inserted_id)
        return payload
     