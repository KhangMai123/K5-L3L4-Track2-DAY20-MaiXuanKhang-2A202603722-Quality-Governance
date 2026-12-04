import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import duckdb
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.harness import ci_matrix
from lib.io import read_jsonl, read_yaml, write_json
from lib.paths import CONTRACTS, FIXTURES, RESULTS, SCHEMAS


def run(out):
    """Nhận thư mục đích cho JUnit và JSON parity.
    Trả danh sách kết quả DCC và core theo ca, đồng thời ghi out/dcc_parity.json dạng
    {"cases": [{"case", "core", "breaking_exit", "ci_exit", ...}], "explanation": "..."}.
    Báo lỗi rõ nếu thiếu CLI. Ghi kết quả CLI kể cả khi phát hiện breaking.
    Ghi 3 ca đối chiếu cho 1 minor và 2 major.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s38–s44.
    """
    binary = os.environ.get("LAB_DCC_BIN") or shutil.which("datacontract")
    if binary:
        command = [str(Path(binary).resolve())]
    else:
        uv = shutil.which("uv")
        if not uv:
            raise RuntimeError("Cần datacontract-cli 1.2.12 hoặc uv để chạy S2")
        command = [uv, "--no-python-downloads", "tool", "run", "--python", sys.executable,
                   "--from", "datacontract-cli[duckdb]==1.2.12", "datacontract"]

    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixture = FIXTURES / "cp3"
    base = CONTRACTS / "orders.odcs.yaml"
    cases = []
    with TemporaryDirectory(prefix="day20-dcc-") as directory:
        work = Path(directory)
        database = work / "orders.duckdb"
        columns = ("order_id", "customer_id", "order_status", "amount_vnd", "currency")
        with duckdb.connect(str(database), config={"storage_compatibility_version": "v1.4.0", "threads": 2}) as con:
            con.execute(
                "CREATE TABLE orders (order_id VARCHAR PRIMARY KEY, customer_id VARCHAR NOT NULL, "
                "order_status VARCHAR NOT NULL, amount_vnd INTEGER NOT NULL, currency VARCHAR NOT NULL)"
            )
            con.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", [
                tuple(row[name] for name in columns) for row in read_jsonl(fixture / "orders_v2.jsonl")
            ])

        for case, core in ci_matrix(work / "core").items():
            candidate = fixture / ("minor_rename.odcs.yaml" if case == "minor_rename" else "major.odcs.yaml")
            breaking = subprocess.run(
                [*command, "breaking", "--no-inline-references", str(base), str(candidate)],
                cwd=work, capture_output=True, encoding="utf-8", errors="replace", timeout=60,
            )
            if breaking.returncode not in (0, 1):
                raise RuntimeError(f"datacontract breaking không chạy được cho {case}: mã {breaking.returncode}")

            contract = read_yaml(candidate)
            contract["servers"] = [{"server": "lab", "type": "duckdb", "database": database.name}]
            local = work / f"{case}.odcs.yaml"
            local.write_text(yaml.safe_dump(contract, sort_keys=False), encoding="utf-8")
            junit = out / f"{case}.xml"
            junit.unlink(missing_ok=True)
            checked = subprocess.run(
                [*command, "ci", "--server", "lab", "--output-format", "junit", "--output", str(junit),
                 "--json-schema", str(SCHEMAS / "odcs-3.2.0.json"), "--no-inline-references", str(local)],
                cwd=work, capture_output=True, encoding="utf-8", errors="replace", timeout=60,
            )
            if not junit.is_file():
                message = (checked.stdout + checked.stderr).strip().splitlines()
                raise RuntimeError(f"datacontract ci không ghi JUnit cho {case}: {message[-1:]}")
            cases.append({"case": case, "core": core.decision, "core_reason": core.reason,
                          "breaking_exit": breaking.returncode, "ci_exit": checked.returncode,
                          "junit": junit.name})
    write_json(out / "dcc_parity.json", {
        "cases": cases,
        "explanation": "DCC so sánh cấu trúc và kiểm schema dữ liệu DuckDB. Cổng Core còn kiểm "
                       "SemVer, phê duyệt của consumer gắn SHA-256 và migration.",
    })
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
