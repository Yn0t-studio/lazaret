"""Session log: JSON lines, one per event, outside any shared folder.

Each line has `timestamp`, `event` and `data`. The default location is
~/.lazaret/logs/<timestamp>.log. The OpenRouter key never reaches this
module: the loop only records message and tool content, and the key lives
solely in the model client.
"""

import json
from datetime import datetime, timezone
from pathlib import Path


def default_log_dir():
    return Path.home() / ".lazaret" / "logs"


class SessionLog:
    def __init__(self, path):
        self.path = Path(path)

    @classmethod
    def create(cls, directory=None):
        """Open a new log file named by the current time in `directory`."""
        directory = (Path(directory) if directory is not None
                     else default_log_dir())
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S-%fZ")
        return cls(directory / f"{stamp}.log")

    def record(self, event, data):
        """Append one JSON line with `timestamp`, `event` and `data`."""
        line = {"timestamp": datetime.now(timezone.utc).isoformat(),
                "event": event, "data": data}
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(line) + "\n")
