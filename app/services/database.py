"""데이터베이스 서비스 (SQLite)"""
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from typing import Optional, List, Dict, Any
from datetime import datetime
import json
from loguru import logger

from app.core.config import config


class Database:
    """SQLite 데이터베이스 관리"""

    def __init__(self):
        self.db_path = Path(config.database_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()

    def _init_tables(self):
        """테이블 초기화"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 분석 이력 테이블
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analysis_history (
                    id VARCHAR(36) PRIMARY KEY,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    client_ip VARCHAR(45),
                    input_hash VARCHAR(64) NOT NULL,
                    input_text TEXT NOT NULL,
                    input_length INTEGER,
                    output_text TEXT NOT NULL,
                    output_length INTEGER,
                    error_types TEXT,
                    keywords TEXT,
                    modules TEXT,
                    error_count INTEGER,
                    processing_time_ms INTEGER,
                    code_rag_docs_used INTEGER,
                    history_rag_docs_used INTEGER,
                    similar_case_ids TEXT,
                    is_resolved BOOLEAN DEFAULT NULL,
                    usefulness_score INTEGER DEFAULT NULL,
                    feedback_note TEXT,
                    status VARCHAR(20) DEFAULT 'success'
                )
            """)

            # Code RAG 빌드 로그 테이블
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS code_rag_build_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    build_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                    trigger_type VARCHAR(20),
                    file_count INTEGER,
                    chunk_count INTEGER,
                    build_duration_sec INTEGER,
                    git_commit_hash VARCHAR(40),
                    status VARCHAR(20)
                )
            """)

            # History RAG 통계 테이블
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS history_rag_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    total_records INTEGER,
                    total_input_chunks INTEGER,
                    total_output_chunks INTEGER,
                    total_pair_chunks INTEGER,
                    oldest_record_date DATETIME,
                    newest_record_date DATETIME
                )
            """)

            # 인덱스 생성
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_analysis_history_input_hash ON analysis_history(input_hash)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_analysis_history_created_at ON analysis_history(created_at)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_analysis_history_error_types ON analysis_history(error_types)")

            conn.commit()
            logger.info("Database tables initialized")

    @contextmanager
    def _get_connection(self):
        """데이터베이스 연결 컨텍스트 매니저"""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    # ==================== 분석 이력 CRUD ====================

    def save_analysis(self, analysis_data: dict) -> str:
        """분석 결과 저장"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO analysis_history (
                    id, client_ip, input_hash, input_text, input_length,
                    output_text, output_length, error_types, keywords, modules,
                    error_count, processing_time_ms, code_rag_docs_used,
                    history_rag_docs_used, similar_case_ids, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                analysis_data["id"],
                analysis_data.get("client_ip"),
                analysis_data["input_hash"],
                analysis_data["input_text"],
                len(analysis_data["input_text"]),
                analysis_data["output_text"],
                len(analysis_data["output_text"]),
                json.dumps(analysis_data.get("error_types", []), ensure_ascii=False),
                json.dumps(analysis_data.get("keywords", []), ensure_ascii=False),
                json.dumps(analysis_data.get("modules", []), ensure_ascii=False),
                analysis_data.get("error_count", 0),
                analysis_data.get("processing_time_ms", 0),
                analysis_data.get("code_rag_docs_used", 0),
                analysis_data.get("history_rag_docs_used", 0),
                json.dumps(analysis_data.get("similar_case_ids", []), ensure_ascii=False),
                analysis_data.get("status", "success")
            ))

            conn.commit()
            return analysis_data["id"]

    def get_analysis(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        """분석 결과 조회"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM analysis_history WHERE id = ?", (analysis_id,))
            row = cursor.fetchone()

            if row:
                return self._row_to_dict(row)
            return None

    def get_analysis_list(self, page: int = 1, limit: int = 20) -> tuple:
        """분석 이력 목록 조회"""
        offset = (page - 1) * limit

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 전체 개수
            cursor.execute("SELECT COUNT(*) FROM analysis_history")
            total = cursor.fetchone()[0]

            # 목록 조회
            cursor.execute("""
                SELECT id, created_at, error_types, is_resolved, usefulness_score
                FROM analysis_history
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """, (limit, offset))

            records = []
            for row in cursor.fetchall():
                records.append({
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "error_types": json.loads(row["error_types"] or "[]"),
                    "is_resolved": row["is_resolved"],
                    "usefulness_score": row["usefulness_score"]
                })

            return records, total

    def update_analysis_feedback(self, analysis_id: str, is_resolved: Optional[bool],
                                  usefulness_score: Optional[int], feedback_note: Optional[str]) -> bool:
        """분석 이력 피드백 업데이트"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            updates = []
            values = []

            if is_resolved is not None:
                updates.append("is_resolved = ?")
                values.append(is_resolved)

            if usefulness_score is not None:
                updates.append("usefulness_score = ?")
                values.append(usefulness_score)

            if feedback_note is not None:
                updates.append("feedback_note = ?")
                values.append(feedback_note)

            if not updates:
                return False

            values.append(analysis_id)
            query = f"UPDATE analysis_history SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()

            return cursor.rowcount > 0

    def delete_analysis(self, analysis_id: str) -> bool:
        """분석 이력 삭제"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM analysis_history WHERE id = ?", (analysis_id,))
            conn.commit()
            return cursor.rowcount > 0

    def get_history_stats(self) -> dict:
        """History RAG 통계 조회"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM analysis_history")
            total = cursor.fetchone()[0]

            cursor.execute("SELECT MIN(created_at), MAX(created_at) FROM analysis_history")
            date_row = cursor.fetchone()

            cursor.execute("""
                SELECT
                    SUM(CASE WHEN is_resolved = 1 THEN 1 ELSE 0 END) as resolved,
                    SUM(CASE WHEN is_resolved = 0 THEN 1 ELSE 0 END) as unresolved,
                    SUM(CASE WHEN is_resolved IS NULL THEN 1 ELSE 0 END) as unknown
                FROM analysis_history
            """)
            resolution_row = cursor.fetchone()

            return {
                "total_records": total,
                "date_range": {
                    "oldest": date_row[0],
                    "newest": date_row[1]
                },
                "resolution_stats": {
                    "resolved": resolution_row[0] or 0,
                    "unresolved": resolution_row[1] or 0,
                    "unknown": resolution_row[2] or 0
                }
            }

    def cleanup_old_records(self, max_age_days: Optional[int] = None, max_records: Optional[int] = None) -> int:
        """오래된 레코드 정리"""
        deleted = 0

        with self._get_connection() as conn:
            cursor = conn.cursor()

            if max_age_days:
                cursor.execute("""
                    DELETE FROM analysis_history
                    WHERE created_at < datetime('now', '-' || ? || ' days')
                """, (max_age_days,))
                deleted += cursor.rowcount

            if max_records:
                cursor.execute("SELECT COUNT(*) FROM analysis_history")
                total = cursor.fetchone()[0]

                if total > max_records:
                    delete_count = total - max_records
                    cursor.execute("""
                        DELETE FROM analysis_history
                        WHERE id IN (
                            SELECT id FROM analysis_history
                            ORDER BY created_at ASC
                            LIMIT ?
                        )
                    """, (delete_count,))
                    deleted += cursor.rowcount

            conn.commit()

        return deleted

    # ==================== Code RAG 빌드 로그 ====================

    def log_code_rag_build(self, trigger_type: str, file_count: int, chunk_count: int,
                           build_duration_sec: int, git_commit_hash: Optional[str], status: str):
        """Code RAG 빌드 로그 저장"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO code_rag_build_logs
                (trigger_type, file_count, chunk_count, build_duration_sec, git_commit_hash, status)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (trigger_type, file_count, chunk_count, build_duration_sec, git_commit_hash, status))
            conn.commit()

    def get_last_build_info(self) -> Optional[dict]:
        """마지막 빌드 정보 조회"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM code_rag_build_logs
                ORDER BY build_time DESC LIMIT 1
            """)
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None

    def _row_to_dict(self, row) -> dict:
        """Row를 딕셔너리로 변환"""
        d = dict(row)
        # JSON 필드 파싱
        for key in ["error_types", "keywords", "modules", "similar_case_ids"]:
            if key in d and d[key]:
                try:
                    d[key] = json.loads(d[key])
                except json.JSONDecodeError:
                    d[key] = []
        return d


# 싱글톤 인스턴스
db = Database()
