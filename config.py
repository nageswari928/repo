import os

from dotenv import load_dotenv

load_dotenv()


def get_ado_settings() -> dict[str, str | None]:
    return {
        "organization": os.getenv("ADO_ORGANIZATION") or os.getenv("ADO_ORG"),
        "project": os.getenv("ADO_PROJECT"),
        "pat": os.getenv("ADO_PAT"),
    }