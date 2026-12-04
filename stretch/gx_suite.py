from lib.db import STATUSES


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import great_expectations as gx
    import pandas as pd

    if not rows:
        return False
    data = []
    for row in rows:
        customer = row.get("customer_id")
        amount = row.get("amount_vnd")
        valid_type = type(amount) is int and -(2**63) <= amount < 2**63
        data.append({
            "customer_id": customer.strip() or None if isinstance(customer, str) else None,
            "amount_is_integer": valid_type,
            "amount_vnd": amount if valid_type else None,
            "status": row.get("status"),
            "order_id": row.get("order_id"), "source_seq": row.get("source_seq"),
        })
    frame = pd.DataFrame(data)
    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas(name="quality_source")
    asset = source.add_dataframe_asset("orders")
    batch = asset.add_batch_definition_whole_dataframe("orders_batch")
    suite = context.suites.add(gx.ExpectationSuite(name="orders_quality"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="customer_id"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(column="amount_is_integer", value_set=[True]))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="amount_vnd", min_value=0))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="status"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(column="status", value_set=list(STATUSES)))
    suite.add_expectation(gx.expectations.ExpectCompoundColumnsToBeUnique(
        column_list=["order_id", "source_seq"], ignore_row_if="never",
    ))
    validation = context.validation_definitions.add(gx.ValidationDefinition(
        name="validate_orders", data=batch, suite=suite,
    ))
    checkpoint = context.checkpoints.add(gx.Checkpoint(
        name="orders_gate", validation_definitions=[validation], actions=[],
    ))
    return bool(checkpoint.run(batch_parameters={"dataframe": frame}).success)
