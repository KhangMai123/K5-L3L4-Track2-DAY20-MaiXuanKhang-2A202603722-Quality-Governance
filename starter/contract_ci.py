from typing import Literal

from lib.contracts import (contract_columns, contract_primary_key, enum, fixture_valid, logical_type,
                           migration_matches, valid_contract, version)
from lib.types import Approval, Change, CiResult, Contract, Migration, Ownership


def _column_shape(column):
    values = enum(column)
    return logical_type(column), None if values is None else frozenset(values)


def classify_changes(base: Contract, proposed: Contract) -> list[Change]:
    """Nhận hợp đồng ODCS base và candidate đã đọc.
    Trả danh sách Change có trường, dạng thay đổi và mức tương thích.
    Đổi tên được biểu diễn bằng hai thay đổi. Xét cả enum, khóa chính và mô tả.
    Đổi status thành order_status từ 1.4.0 lên 1.5.0 tạo 2 thay đổi phá tương thích.
    kind thuộc REMOVE, ADD, TYPE, REQUIRED, ENUM, DESCRIPTION, CLASSIFICATION, PRIMARY_KEY.
    classification là BREAKING hoặc COMPATIBLE theo docs/CONTRACT_RULES.md.
    Phần cột mất và cột thêm đã cấp sẵn. Cần bổ sung cột chung và khóa chính.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    old, new = contract_columns(base), contract_columns(proposed)
    changes = []
    for field in sorted(old.keys() - new.keys()):
        changes.append(Change(field, "REMOVE", "BREAKING", old[field]))
    for field in sorted(new.keys() - old.keys()):
        classification = "BREAKING" if new[field].get("required") else "COMPATIBLE"
        changes.append(Change(field, "ADD", classification, after=new[field]))
    for field in sorted(old.keys() & new.keys()):
        before, after = old[field], new[field]
        (old_type, old_values) = _column_shape(before)
        (new_type, new_values) = _column_shape(after)
        if old_type != new_type:
            classification = "COMPATIBLE" if (old_type, new_type) == ("int", "bigint") else "BREAKING"
            changes.append(Change(field, "TYPE", classification, old_type, new_type))

        was_required, is_required = bool(before.get("required")), bool(after.get("required"))
        if was_required != is_required:
            classification = "BREAKING" if is_required else "COMPATIBLE"
            changes.append(Change(field, "REQUIRED", classification, was_required, is_required))

        if old_values != new_values:
            compatible = new_values is None or (old_values is not None and old_values <= new_values)
            changes.append(Change(field, "ENUM", "COMPATIBLE" if compatible else "BREAKING",
                                  enum(before), enum(after)))

        for property_name, kind in (("description", "DESCRIPTION"), ("classification", "CLASSIFICATION")):
            previous, current = before.get(property_name), after.get(property_name)
            if previous != current:
                changes.append(Change(field, kind, "COMPATIBLE", previous, current))

    old_key, new_key = contract_primary_key(base), contract_primary_key(proposed)
    if old_key != new_key:
        changes.append(Change("primary_key", "PRIMARY_KEY", "BREAKING", old_key, new_key))
    return changes


def required_bump(changes: list[Change]) -> Literal["major", "minor", "patch"]:
    """Nhận danh sách Change từ phép so hợp đồng.
    Trả major, minor hoặc patch tối thiểu theo thay đổi nghiêm trọng nhất.
    Danh sách rỗng có mức tối thiểu patch.
    Thêm 1 cột optional và sửa 1 mô tả yêu cầu minor, ví dụ 1.4.0 lên 1.5.0.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if any(change.classification == "BREAKING" for change in changes):
        return "major"
    if any(change.kind != "DESCRIPTION" for change in changes):
        return "minor"
    return "patch"


def _has_rename_aliases(changes, migration):
    additions = {}
    for change in changes:
        if change.kind == "ADD":
            additions.setdefault(_column_shape(change.after), set()).add(change.field)
    for change in changes:
        if change.kind == "REMOVE":
            equivalent = additions.get(_column_shape(change.before))
            if equivalent and migration.aliases.get(change.field) not in equivalent:
                return False
    return True


def contract_gate(base: Contract, proposed: Contract, migration: Migration | None,
                  trusted_approvals: list[Approval], ownership: Ownership,
                  rows: list[dict[str, object]]) -> CiResult:
    """Nhận base, candidate, migration tùy chọn, registry phê duyệt tin cậy, ownership và các hàng fixture.
    Trả CiResult(decision, reason, fixture_check, changes). decision là PASS hoặc BLOCK.
    reason theo bảng "Thứ tự quyết định" trong docs/CONTRACT_RULES.md. Hai reason khi PASS là
    COMPATIBLE_CHANGE (không tăng major) và MIGRATION_VERIFIED (tăng major).
    fixture_check là SKIPPED khi chưa chạy fixture, PASS hoặc FAIL khi đã chạy.
    version(contract) trả bộ số (major, minor, patch). migration_matches và fixture_valid
    được cấp sẵn trong lib/contracts.py.
    Kiểm hình dạng và phiên bản trước khi kiểm phê duyệt, migration và fixture. Fixture rỗng không xác nhận migration.
    Đổi cột ở 1.5.0 bị BLOCK. Candidate 2.0.0 cần đủ phê duyệt khớp digest và fixture đạt.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if (not valid_contract(base) or not valid_contract(proposed)
            or base.document["id"] != proposed.document["id"]):
        return CiResult("BLOCK", "INVALID_CONTRACT")
    changes = classify_changes(base, proposed)
    old_version, new_version = version(base), version(proposed)
    bump = required_bump(changes)
    is_major = new_version[0] > old_version[0]
    if bump == "major" and not is_major:
        return CiResult("BLOCK", "BREAKING_REQUIRES_MAJOR", changes=changes)
    if new_version <= old_version or (bump == "minor" and new_version[:2] == old_version[:2]):
        return CiResult("BLOCK", "VERSION_BUMP_TOO_SMALL", changes=changes)

    if is_major:
        approved = {
            approval.consumer_id for approval in trusted_approvals
            if approval.to_version == proposed.document["version"]
            and approval.candidate_sha256 == proposed.sha256
        }
        if not ownership.required_consumers <= approved:
            return CiResult("BLOCK", "MISSING_CONSUMER_APPROVAL", changes=changes)
        if (not migration_matches(base, proposed, migration)
                or not _has_rename_aliases(changes, migration)):
            return CiResult("BLOCK", "MIGRATION_MISMATCH", changes=changes)

    if not fixture_valid(proposed, rows, migration if is_major else None):
        return CiResult("BLOCK", "FIXTURE_FAILED", "FAIL", changes)
    reason = "MIGRATION_VERIFIED" if is_major else "COMPATIBLE_CHANGE"
    return CiResult("PASS", reason, "PASS", changes)
