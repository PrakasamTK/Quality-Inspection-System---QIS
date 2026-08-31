import os
import sqlite3
import tempfile
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.db.session as session_module
from app.db.init_db import create_tables


class SchemaCompatibilityTests(unittest.TestCase):
    def test_create_tables_adds_missing_sqlite_columns(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)

        old_engine = session_module.engine
        old_session_local = session_module.SessionLocal

        try:
            new_engine = create_engine(f"sqlite:///{path}", future=True)
            session_module.engine = new_engine
            session_module.SessionLocal = sessionmaker(
                bind=new_engine, autoflush=False, autocommit=False, future=True
            )

            with sqlite3.connect(path) as conn:
                conn.execute(
                    """
                    CREATE TABLE inspections (
                        id INTEGER PRIMARY KEY,
                        record_id TEXT,
                        inspected_at DATETIME,
                        machine_id TEXT,
                        batch_id TEXT,
                        product_code TEXT,
                        operator_id TEXT,
                        shift TEXT,
                        defect_probability REAL,
                        predicted_defect INTEGER,
                        risk_band TEXT,
                        threshold_used REAL,
                        model_version TEXT,
                        inference_ms REAL,
                        actual_defect INTEGER,
                        defect_type TEXT,
                        defect_severity TEXT,
                        inspection_result TEXT
                    )
                    """
                )
                conn.commit()

            create_tables()

            with sqlite3.connect(path) as conn:
                columns = [row[1] for row in conn.execute("PRAGMA table_info(inspections)").fetchall()]
                self.assertIn("torque_nm", columns)
        finally:
            session_module.engine = old_engine
            session_module.SessionLocal = old_session_local
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
