import os
import tempfile

storage = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", f"sqlite:///{storage.name}/test.db"
)
os.environ.update(
    PLANNER_TZ="America/New_York", AVAILABLE_FROM="08:00", AVAILABLE_UNTIL="22:00"
)
