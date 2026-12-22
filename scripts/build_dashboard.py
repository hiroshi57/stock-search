"""テンプレHTML + データJSON を結合し、単一の自己完結 dashboard.html を書き出す。

    python scripts/build_dashboard.py            # dashboard_data.json -> dashboard.html
    python scripts/build_dashboard.py --data x.json --template scripts/dashboard_template.html --out dashboard.html

外部ライブラリ・webfont・CDN は読み込まない（テンプレ側で厳守）。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default="scripts/dashboard_template.html")
    ap.add_argument("--data", default="dashboard_data.json")
    ap.add_argument("--out", default="dashboard.html")
    args = ap.parse_args()

    template = Path(args.template).read_text(encoding="utf-8")
    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    if "__DATA__" not in template:
        raise SystemExit("テンプレに __DATA__ プレースホルダがありません")
    # JSON は </script> を含まない想定だが、万一に備えてエスケープ
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = template.replace("__DATA__", payload)
    Path(args.out).write_text(html, encoding="utf-8")
    print(
        f"wrote {args.out} ({len(html):,} bytes, {data['meta']['universe_count']} stocks)"
    )


if __name__ == "__main__":
    main()
