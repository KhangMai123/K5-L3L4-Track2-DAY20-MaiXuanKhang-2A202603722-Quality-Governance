import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit
from http.client import HTTPConnection
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.io import canonical, read_jsonl, write_json
from lib.paths import RESULTS
from lib.runevent import validate


def _edges(namespace, dataset, facet):
    return {
        ((source["namespace"], source["name"], source["field"]), (namespace, dataset, name))
        for name, column in facet.get("fields", {}).items()
        for source in column["inputFields"]
    }


def replay(events, url, out):
    """Nhận đường dẫn JSONL, địa chỉ API và tệp JSON kết quả.
    Trả danh sách mã HTTP đã nhận (theo thứ tự event) và ghi kèm danh sách job vào tệp out.
    Xác thực schema mỗi event trước khi gửi. Phân biệt lỗi HTTP với mã 200 hoặc 201.
    Ca full gửi 8 event. Run A nhận 8 mã HTTP 201.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch7 s75–s82.
    """
    records = read_jsonl(events)
    for event in records:
        validate(event)
    target = urlsplit(url)
    compose_hosts = {"127.0.0.1", "localhost", "::1", "api"}
    if (target.scheme != "http" or target.hostname not in compose_hosts or target.username is not None
            or target.path != "/api/v1/lineage" or target.query or target.fragment):
        raise ValueError("Chỉ phát OpenLineage tới API Marquez của lab")

    connection = HTTPConnection(target.hostname, target.port, timeout=5)
    codes, jobs, edges = [], [], set()
    def get_json(route):
        connection.request("GET", route)
        with connection.getresponse() as response:
            content = response.read()
            if response.status != 200:
                raise RuntimeError(f"Không đọc được metadata Marquez, HTTP {response.status}")
            return json.loads(content)

    try:
        for event in records:
            connection.request("POST", target.path, body=canonical(event).encode("utf-8"),
                               headers={"Content-Type": "application/json"})
            with connection.getresponse() as response:
                response.read()
                if response.status not in (200, 201):
                    raise RuntimeError(f"Marquez từ chối RunEvent, HTTP {response.status}")
                codes.append(response.status)

        terminal_runs = {
            (event["job"]["namespace"], event["job"]["name"]): event["run"]["runId"]
            for event in records if event["eventType"] in ("COMPLETE", "FAIL")
        }
        for (namespace, name), expected in sorted(terminal_runs.items()):
            route = f"/api/v1/namespaces/{quote(namespace, safe='')}/jobs/{quote(name, safe='')}"
            entry = get_json(route)
            run = (entry.get("latestRun") or {}).get("id")
            if run != expected:
                raise RuntimeError(f"Run ID của job {name} không khớp RunEvent đã gửi")
            jobs.append({"namespace": namespace, "name": name, "run_id": run})
        output_facets = {
            (output["namespace"], output["name"]): output["facets"]["columnLineage"]
            for event in records if event["eventType"] == "COMPLETE"
            for output in event["outputs"] if "columnLineage" in output.get("facets", {})
        }
        for (namespace, name), facet in sorted(output_facets.items()):
            route = f"/api/v1/namespaces/{quote(namespace, safe='')}/datasets/{quote(name, safe='')}"
            stored = get_json(route).get("facets", {}).get("columnLineage", {})
            observed = _edges(namespace, name, stored)
            if observed != _edges(namespace, name, facet):
                raise RuntimeError(f"Hướng cạnh cột trong Marquez không khớp RunEvent cho {name}")
            edges.update(observed)
    finally:
        connection.close()

    write_json(out, {"http_codes": codes, "jobs": jobs,
                     "column_edges": [{"source": source, "target": target} for source, target in sorted(edges)]})
    return codes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phát lại RunEvent vào Marquez")
    parser.add_argument("--events", type=Path, default=RESULTS / "lineage/full/events.jsonl")
    port = int(os.environ.get("LAB_PORT_BASE", 29200)) + 1
    parser.add_argument("--url", default=f"http://127.0.0.1:{port}/api/v1/lineage")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch/marquez_jobs.json")
    args = parser.parse_args()
    replay(args.events, args.url, args.out)
