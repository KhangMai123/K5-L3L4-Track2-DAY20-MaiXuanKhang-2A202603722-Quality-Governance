"""S13: xuất kết quả chất lượng thành metric Prometheus (Track 5 / Module 6: Prometheus + Grafana).

Job batch không sống đủ lâu để Prometheus scrape, nên mẫu chuẩn là đẩy lên Pushgateway
rồi Prometheus scrape Pushgateway với honor_labels: true. Bài này viết định dạng text exposition
bằng tay để hiểu nó; khi làm thật có thể dùng prometheus-client (CollectorRegistry + push_to_gateway).
"""

from http.client import HTTPConnection
from math import isfinite
from urllib.parse import quote, urlsplit

from lib.clock import parse_utc


ACTION_LEVEL = {"PASS": 0, "WARN": 1, "QUARANTINE": 2, "HOLD": 3}


def render_metrics(rules: list, batch_action: str, finished_at: str) -> str:
    """Nhận kết quả luật [{"rule_id", "dimension", "pass_rate" (0–100 hoặc None), "eligible_count"}],
    hành động của batch (PASS/WARN/QUARANTINE/HOLD) và mốc kết thúc UTC "...Z".
    Trả văn bản text exposition 0.0.4, mỗi họ metric có dòng # HELP và # TYPE gauge:
    - n20_quality_rule_pass_ratio{dimension,rule_id}: pass_rate / 100, làm tròn 4 chữ số.
      Luật có pass_rate None (không có hàng đủ điều kiện) thì bỏ qua, không phát NaN.
    - n20_quality_rule_eligible_rows{dimension,rule_id}: eligible_count (mọi luật).
    - n20_quality_batch_action_level: theo ACTION_LEVEL.
    - n20_quality_last_success_timestamp_seconds: epoch giây của finished_at, chỉ khi batch PASS hoặc WARN.
    Nhãn sắp theo tên; giá trị nhãn thoát \\ thành \\\\, " thành \\" và xuống dòng thành \\n.
    Mẫu trong cùng họ sắp theo rule_id. Văn bản kết thúc bằng một ký tự xuống dòng.
    """
    def label(value):
        return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")

    def family(name, help_text, samples):
        return [f"# HELP {name} {help_text}", f"# TYPE {name} gauge",
                *(f"{name}{labels} {value}" for labels, value in samples)]

    ratios, counts = [], []
    for rule in sorted(rules, key=lambda rule: rule["rule_id"]):
        labels = f'{{dimension="{label(rule["dimension"])}",rule_id="{label(rule["rule_id"])}"}}'
        count = rule["eligible_count"]
        if type(count) is not int or count < 0:
            raise ValueError("Mẫu số của metric phải là số nguyên không âm")
        counts.append((labels, count))
        rate = rule["pass_rate"]
        if rate is not None:
            if not isfinite(rate) or not 0 <= rate <= 100:
                raise ValueError("Tỷ lệ đạt phải hữu hạn và nằm trong [0, 100]")
            ratios.append((labels, round(rate / 100, 4)))

    lines = family("n20_quality_rule_pass_ratio", "Fraction of eligible units passing.", ratios)
    lines += family("n20_quality_rule_eligible_rows", "Number of eligible units.", counts)
    lines += family("n20_quality_batch_action_level", "Batch action severity.",
                    [("", ACTION_LEVEL[batch_action])])
    if batch_action in ("PASS", "WARN"):
        lines += family("n20_quality_last_success_timestamp_seconds", "Time of successful batch completion.",
                        [("", parse_utc(finished_at).timestamp())])
    return "\n".join(lines) + "\n"


def push_metrics(text: str, gateway_url: str, job: str = "n20_quality") -> int:
    """Gửi metrics tới Pushgateway cục bộ và trả mã HTTP.
    Dùng PUT khi có mốc thành công. Các lô khác dùng POST để giữ lại mốc đang có.
    """
    target = urlsplit(gateway_url)
    if (target.scheme != "http" or target.hostname != "127.0.0.1" or target.username is not None
            or target.query or target.fragment or target.path not in ("", "/")):
        raise ValueError("Pushgateway phải là HTTP cục bộ trên 127.0.0.1")
    has_success = any(line.startswith("n20_quality_last_success_timestamp_seconds ")
                      for line in text.splitlines())
    method = "PUT" if has_success else "POST"
    connection = HTTPConnection(target.hostname, target.port, timeout=5)
    try:
        connection.request(method, f"/metrics/job/{quote(job, safe='')}",
                           body=text.encode("utf-8"), headers={"Content-Type": "text/plain; version=0.0.4"})
        with connection.getresponse() as response:
            return response.status
    finally:
        connection.close()
