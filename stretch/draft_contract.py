import argparse
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.contracts import load_contract
from lib.io import canonical, read_json, read_jsonl, write_json, write_text
from lib.llm import draft
from lib.db import STATUSES
from lib.paths import CONTRACTS, DATA, RESULTS, SCHEMAS
from starter.governance import detect_pii, find_pii_spans
from stretch.draft_review import review


def run(out):
    """Nhận thư mục results cần ghi bản nháp, đối chiếu và usage.
    Trả danh sách vấn đề từ bản nháp so với hợp đồng chuẩn.
    Xử lý YAML sai hoặc YAML bọc trong code fence. Mặc định mock.
    Mẫu tối đa 50 lần nhận cho bản nháp mock có 4 sai lệch.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    samples = []
    for receipt in read_jsonl(DATA / "integration/order_events.jsonl")[:50]:
        after = receipt.get("after") if isinstance(receipt, dict) else None
        if not isinstance(after, dict):
            continue
        sample = {}
        amount = after.get("amount_vnd")
        if type(amount) is int and 0 <= amount < 2**63 and detect_pii(str(amount)) is None:
            sample["amount_vnd"] = amount
        if after.get("status") in STATUSES:
            sample["status"] = after["status"]
        if after.get("currency") == "VND":
            sample["currency"] = "VND"
        samples.append(sample)

    response = draft([
        {"role": "system", "content": "Return only ODCS 3.2.0 DataContract YAML for orders. "
         "Include named schema properties with logical types, required fields, primary key, "
         "status enum and a classification for phone. Do not include examples or raw identifiers."},
        {"role": "user", "content": "Columns: order_id, customer_id, amount_vnd, currency, status, phone. "
         "Sanitized examples of business fields: " + canonical(samples)},
    ], out).strip()
    lines = response.splitlines()
    fence = chr(96) * 3
    if len(lines) >= 3 and lines[0].lower() in {fence, fence + "yaml", fence + "yml"} and lines[-1] == fence:
        response = "\n".join(lines[1:-1])

    safe_to_store = not find_pii_spans(response)
    issues = ["INVALID_DRAFT"]
    if safe_to_store:
        try:
            document = yaml.safe_load(response)
            validator = Draft202012Validator(read_json(SCHEMAS / "odcs-subset-3.2.0.json"))
            if validator.is_valid(document):
                issues = review(document, load_contract(CONTRACTS / "orders.odcs.yaml"),
                                load_contract(CONTRACTS / "customers.odcs.yaml"))
        except (yaml.YAMLError, TypeError):
            pass

    evidence = out / "stretch"
    draft_path = evidence / "draft.odcs.yaml"
    if safe_to_store:
        write_text(draft_path, response + "\n")
    else:
        draft_path.unlink(missing_ok=True)
    write_json(evidence / "draft_review.json", {"issues": issues})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
