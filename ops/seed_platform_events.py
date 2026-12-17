#!/usr/bin/env python3
"""Idempotently create and seed platform_events inside the production container.

The script never deletes rows. Existing matching (event_time, content) pairs are
left untouched so it is safe to rerun after an interrupted transfer.
"""
import json
import os
from pathlib import Path

import pymysql


def main():
    seed_file = Path(os.environ.get('PLATFORM_EVENTS_SEED', '/tmp/platform_history_seed.json'))
    events = json.loads(seed_file.read_text(encoding='utf-8-sig'))
    conn = pymysql.connect(
        host=os.environ['DB_HOST'], port=int(os.environ.get('DB_PORT', '3306')),
        user=os.environ['DB_USER'], password=os.environ['DB_PASSWORD'],
        database=os.environ.get('DB_NAME', 'case_analysis'), charset='utf8mb4',
        autocommit=False,
    )
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS platform_events (
                    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    event_time VARCHAR(100) NOT NULL,
                    content TEXT NOT NULL,
                    sort_key INT NOT NULL DEFAULT 0,
                    visible TINYINT(1) NOT NULL DEFAULT 1,
                    created_by INT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    KEY idx_platform_events_sort (sort_key),
                    KEY idx_platform_events_visible (visible)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)
            inserted = 0
            for event in events:
                cur.execute(
                    'SELECT id FROM platform_events WHERE event_time=%s AND content=%s LIMIT 1',
                    (event['event_time'], event['content']),
                )
                if cur.fetchone():
                    continue
                cur.execute(
                    'INSERT INTO platform_events (event_time, content, sort_key, visible) VALUES (%s, %s, %s, %s)',
                    (event['event_time'], event['content'], int(event.get('sort_key') or 0), int(bool(event.get('visible', 1)))),
                )
                inserted += 1
            conn.commit()
            cur.execute('SELECT COUNT(*) FROM platform_events')
            total = int(cur.fetchone()[0])
        print(json.dumps({'seed_total': len(events), 'inserted': inserted, 'table_total': total}, ensure_ascii=False))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == '__main__':
    main()
