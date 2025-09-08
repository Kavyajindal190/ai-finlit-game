# engine/storage.py
import sqlite3
from datetime import datetime
from typing import List, Optional

DB_PATH = "game.db"

DDL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT NOT NULL,
  wealth INTEGER NOT NULL,
  risk INTEGER NOT NULL,
  literacy INTEGER NOT NULL,
  difficulty TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS turns (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id INTEGER NOT NULL,
  turn_index INTEGER NOT NULL,
  scenario_json TEXT NOT NULL,
  user_choice TEXT NOT NULL,
  outcome_json TEXT NOT NULL,
  wealth_delta INTEGER NOT NULL,
  risk_delta INTEGER NOT NULL,
  literacy_delta INTEGER NOT NULL,
  FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
"""

def _connect(db_path: str = DB_PATH) -> sqlite3.Connection:
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON;")
    return con

def init_db(db_path: str = DB_PATH) -> None:
    with _connect(db_path) as con:
        con.executescript(DDL)
        con.commit()

def create_session(difficulty: str = "medium",
                   wealth: int = 40, risk: int = 60, literacy: int = 35,
                   db_path: str = DB_PATH) -> int:
    with _connect(db_path) as con:
        cur = con.cursor()
        cur.execute(
            "INSERT INTO sessions (started_at, wealth, risk, literacy, difficulty) VALUES (?,?,?,?,?)",
            (datetime.utcnow().isoformat(), wealth, risk, literacy, difficulty)
        )
        con.commit()
        return cur.lastrowid

def get_session(session_id: int, db_path: str = DB_PATH) -> Optional[dict]:
    with _connect(db_path) as con:
        cur = con.cursor()
        row = cur.execute(
            "SELECT id, started_at, wealth, risk, literacy, difficulty FROM sessions WHERE id=?",
            (session_id,)
        ).fetchone()
        if not row: return None
        keys = ["id", "started_at", "wealth", "risk", "literacy", "difficulty"]
        return dict(zip(keys, row))

def update_session_scores(session_id: int, wealth: int, risk: int, literacy: int,
                          db_path: str = DB_PATH) -> None:
    with _connect(db_path) as con:
        con.execute(
            "UPDATE sessions SET wealth=?, risk=?, literacy=? WHERE id=?",
            (wealth, risk, literacy, session_id)
        )
        con.commit()

def insert_turn(session_id: int, turn_index: int, scenario_json: str, user_choice: str,
                outcome_json: str, wealth_delta: int, risk_delta: int, literacy_delta: int,
                db_path: str = DB_PATH) -> int:
    with _connect(db_path) as con:
        cur = con.cursor()
        cur.execute(
            """INSERT INTO turns
               (session_id, turn_index, scenario_json, user_choice, outcome_json,
                wealth_delta, risk_delta, literacy_delta)
               VALUES (?,?,?,?,?,?,?,?)""",
            (session_id, turn_index, scenario_json, user_choice, outcome_json,
             wealth_delta, risk_delta, literacy_delta)
        )
        con.commit()
        return cur.lastrowid

def list_turns(session_id: int, db_path: str = DB_PATH) -> List[dict]:
    with _connect(db_path) as con:
        cur = con.cursor()
        rows = cur.execute(
            """SELECT id, turn_index, scenario_json, user_choice, outcome_json,
                      wealth_delta, risk_delta, literacy_delta
               FROM turns
               WHERE session_id=?
               ORDER BY turn_index ASC""",
            (session_id,)
        ).fetchall()
        keys = ["id","turn_index","scenario_json","user_choice","outcome_json",
                "wealth_delta","risk_delta","literacy_delta"]
        return [dict(zip(keys, r)) for r in rows]
