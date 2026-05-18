"""通过 DATABASE_URL 在 Supabase 上执行 RLS 初始化 SQL。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

MIGRATION = ROOT / "supabase" / "migrations" / "20260518000000_init_rls_policies.sql"


def main() -> int:
    database_url = os.getenv("DATABASE_URL") or os.getenv("SUPABASE_DB_URL")
    if not database_url:
        print(
            "请在 .env 中设置 DATABASE_URL（Supabase → Project Settings → Database → Connection string）",
            file=sys.stderr,
        )
        return 1

    try:
        import psycopg2
    except ImportError:
        print("请安装: pip install psycopg2-binary", file=sys.stderr)
        return 1

    sql = MIGRATION.read_text(encoding="utf-8")
    conn = psycopg2.connect(database_url)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
        print("Supabase RLS 策略初始化完成。")
        return 0
    except Exception as exc:
        print(f"执行失败: {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
