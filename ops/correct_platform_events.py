#!/usr/bin/env python3
"""Safely correct the initial platform_events import in place.

The guard intentionally aborts when the table is not the untouched 89-row
initial import. It therefore cannot overwrite later administrator edits.
"""
import json
import os
from pathlib import Path

import pymysql


def main():
    seed_file = Path(os.environ.get('PLATFORM_EVENTS_SEED', '/tmp/platform_history_seed.json'))
    events = json.loads(seed_file.read_text(encoding='utf-8-sig'))
    if len(events) != 89:
        raise RuntimeError(f'校正数据应为89条，实际为{len(events)}条')

    conn = pymysql.connect(
        host=os.environ['DB_HOST'], port=int(os.environ.get('DB_PORT', '3306')),
        user=os.environ['DB_USER'], password=os.environ['DB_PASSWORD'],
        database=os.environ.get('DB_NAME', 'case_analysis'), charset='utf8mb4',
        autocommit=False,
    )
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT id, created_at, updated_at FROM platform_events ORDER BY id')
            rows = cur.fetchall()
            if len(rows) != len(events) or [row[0] for row in rows] != list(range(1, 90)):
                raise RuntimeError('线上记录数量或ID序列已变化，停止校正以保护人工数据')
            if any(row[1] != row[2] for row in rows):
                raise RuntimeError('发现人工修改记录，停止校正以保护人工数据')
            for row, event in zip(rows, events):
                cur.execute(
                    'UPDATE platform_events SET event_time=%s, content=%s, sort_key=%s WHERE id=%s',
                    (event['event_time'], event['content'], int(event['sort_key']), row[0]),
                )
            conn.commit()
            cur.execute('SELECT COUNT(*), SUM(content = \'\'), SUM(CHAR_LENGTH(event_time) > 15) FROM platform_events')
            count, empty_content, long_time = cur.fetchone()
        print(json.dumps({'updated': len(events), 'table_total': int(count), 'empty_content': int(empty_content or 0), 'long_time': int(long_time or 0)}, ensure_ascii=False))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == '__main__':
    main()
