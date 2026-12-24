"""Only write validated integer rankings to a fixed file on main."""
import base64
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

REPO = "A-R-A-C-T/darktide-tierlist"
# GitHub account IDs remain stable across username changes.
EDITORS = {33392750, 46680712, 97560213}  # A-R-A-C-T, Wimzie, D-Lesicki


def api(path, method="GET", data=None):
    req = Request("https://api.github.com/repos/" + REPO + path, method=method,
                  headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                           "Content-Type": "application/json"},
                  data=None if data is None else json.dumps(data).encode())
    with urlopen(req, timeout=20) as r:
        return json.load(r)


def validate(body):
    if not isinstance(body, str) or len(body) > 1024:
        raise ValueError()
    obj = json.loads(body)
    if not isinstance(obj, dict) or set(obj) != {"revision", "rows"}:
        raise ValueError()
    rows = obj["rows"]
    if type(obj["revision"]) is not int or not isinstance(rows, list) or len(rows) != 7:
        raise ValueError()
    if not all(isinstance(row, list) for row in rows):
        raise ValueError()
    ids = [i for row in rows for i in row]
    if not all(type(i) is int for i in ids) or sorted(ids) != list(range(24)):
        raise ValueError()
    return obj


def save(issue):
    if issue["user"]["id"] not in EDITORS or issue["title"] != "Save Tertium rankings":
        return None
    try:
        submitted = validate(issue.get("body"))
    except (ValueError, RecursionError):
        return "Invalid ranking. Please submit a fresh save from the tier list."
    path = "/contents/rankings.json"
    current = api(path + "?ref=main")
    old = validate(base64.b64decode(current["content"]).decode())
    conflict = "Someone saved a newer ranking. Restore shared rankings before saving again."
    if old["revision"] != submitted["revision"]:
        return conflict
    submitted["revision"] += 1
    content = (json.dumps(submitted, indent=2) + chr(10)).encode()
    try:
        api(path, "PUT", dict(branch="main", sha=current["sha"],
            message="Update mission rankings from issue #" + str(issue["number"]),
            content=base64.b64encode(content).decode()))
    except HTTPError as e:
        if e.code == 409:
            return conflict
        raise
    return "Shared rankings saved. Refresh the tier list to load them."


if __name__ == "__main__":
    issue = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["issue"]
    message = save(issue)
    if message:
        path = "/issues/" + str(issue["number"])
        api(path + "/comments", "POST", {"body": message})
        api(path, "PATCH", {"state": "closed"})
