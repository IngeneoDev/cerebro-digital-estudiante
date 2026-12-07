"""Memoria episódica SQLite del Estudiante."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from estudiante.protocol import ActionSignature, Registro


SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks(
  id TEXT PRIMARY KEY,
  family TEXT NOT NULL,
  variant INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS episodes(
  id INTEGER PRIMARY KEY,
  task_id TEXT NOT NULL,
  ts TEXT NOT NULL,
  action_signature TEXT NOT NULL,
  features BLOB NOT NULL,
  outcome TEXT NOT NULL,
  error_class TEXT NOT NULL,
  error_detail TEXT NOT NULL,
  cause_hypothesis TEXT NOT NULL,
  verified INTEGER NOT NULL,
  reward REAL NOT NULL,
  master_tokens INTEGER NOT NULL,
  FOREIGN KEY(task_id) REFERENCES tasks(id)
);
CREATE TABLE IF NOT EXISTS lessons(
  id INTEGER PRIMARY KEY,
  episode_ids TEXT NOT NULL,
  rule TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS neuromod(
  ts TEXT NOT NULL,
  da REAL NOT NULL,
  ht5 REAL NOT NULL,
  ne REAL NOT NULL,
  ach REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS runs(
  run_id TEXT NOT NULL,
  condition TEXT NOT NULL,
  task_id TEXT NOT NULL,
  seed INTEGER NOT NULL,
  success INTEGER NOT NULL,
  attempts INTEGER NOT NULL,
  repeated_errors INTEGER NOT NULL,
  master_tokens INTEGER NOT NULL,
  consult_ms REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS master_runs(
  id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  prompt TEXT NOT NULL,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  status TEXT NOT NULL,
  image TEXT,
  blend TEXT,
  script TEXT,
  explanation TEXT,
  error TEXT,
  rating INTEGER,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback(
  id INTEGER PRIMARY KEY,
  target TEXT NOT NULL,
  run_id TEXT NOT NULL,
  rating INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS learning_steps(
  id INTEGER PRIMARY KEY,
  run_id TEXT NOT NULL,
  backend TEXT NOT NULL,
  task_id TEXT NOT NULL,
  sequence INTEGER NOT NULL,
  stage TEXT NOT NULL,
  status TEXT NOT NULL,
  title TEXT NOT NULL,
  detail TEXT NOT NULL,
  source TEXT NOT NULL,
  elapsed_ms REAL NOT NULL,
  episode_id INTEGER,
  metadata TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contributions(
  id INTEGER PRIMARY KEY,
  episode_id INTEGER NOT NULL,
  agent TEXT NOT NULL,
  model TEXT NOT NULL,
  kind TEXT NOT NULL,
  external_id TEXT,
  prompt TEXT NOT NULL,
  detail TEXT NOT NULL,
  evidence TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_contributions_external ON contributions(external_id) WHERE external_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_contributions_episode ON contributions(episode_id);
CREATE INDEX IF NOT EXISTS idx_learning_steps_run ON learning_steps(run_id, sequence);
CREATE INDEX IF NOT EXISTS idx_learning_steps_backend ON learning_steps(backend, id);
CREATE INDEX IF NOT EXISTS idx_episodes_task ON episodes(task_id);
CREATE INDEX IF NOT EXISTS idx_episodes_signature ON episodes(action_signature);
CREATE TABLE IF NOT EXISTS questions(
  id TEXT PRIMARY KEY,
  backend TEXT NOT NULL,
  question TEXT NOT NULL,
  reason TEXT NOT NULL,
  priority TEXT NOT NULL,
  kind TEXT NOT NULL,
  status TEXT NOT NULL,
  episode_id INTEGER,
  curriculum_id TEXT,
  created_at TEXT NOT NULL,
  resolved_at TEXT
);
CREATE TABLE IF NOT EXISTS architecture_mutations(
  id TEXT PRIMARY KEY,
  backend TEXT NOT NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  hypothesis TEXT NOT NULL,
  params TEXT NOT NULL,
  status TEXT NOT NULL,
  evidence TEXT NOT NULL,
  after_episode_id INTEGER,
  created_at TEXT NOT NULL,
  applied_at TEXT
);
CREATE TABLE IF NOT EXISTS architecture_state(
  backend TEXT PRIMARY KEY,
  version INTEGER NOT NULL,
  kc_added INTEGER NOT NULL,
  kc_per_pattern INTEGER NOT NULL,
  profile TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS architecture_benchmarks(
  sha256 TEXT PRIMARY KEY,
  backend TEXT NOT NULL,
  mutation_id TEXT NOT NULL,
  evidence TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Episode:
    id: int
    task_id: str
    ts: str
    action_signature: ActionSignature
    features: np.ndarray
    outcome: str
    error_class: str
    error_detail: str
    cause_hypothesis: str
    verified: bool
    reward: float
    master_tokens: int

    @property
    def failed(self) -> bool:
        return self.outcome in {"fail", "partial"}


@dataclass(frozen=True)
class Lesson:
    id: int
    episode_ids: list[int]
    rule: str
    status: str
    created_at: str


@dataclass(frozen=True)
class Run:
    run_id: str
    condition: str
    task_id: str
    seed: int
    success: int
    attempts: int
    repeated_errors: int
    master_tokens: int
    consult_ms: float


@dataclass(frozen=True)
class LearningStep:
    id: int
    run_id: str
    backend: str
    task_id: str
    sequence: int
    stage: str
    status: str
    title: str
    detail: str
    source: str
    elapsed_ms: float
    episode_id: int | None
    metadata: dict[str, Any]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "run_id": self.run_id,
            "backend": self.backend,
            "task_id": self.task_id,
            "sequence": self.sequence,
            "stage": self.stage,
            "status": self.status,
            "title": self.title,
            "detail": self.detail,
            "source": self.source,
            "elapsed_ms": self.elapsed_ms,
            "episode_id": self.episode_id,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class Contribution:
    id: int
    episode_id: int
    agent: str
    model: str
    kind: str
    external_id: str | None
    prompt: str
    detail: str
    evidence: dict[str, Any]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "episode_id": self.episode_id,
            "agent": self.agent,
            "model": self.model,
            "kind": self.kind,
            "external_id": self.external_id,
            "prompt": self.prompt,
            "detail": self.detail,
            "evidence": self.evidence,
            "created_at": self.created_at,
        }


class Memory:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript(SCHEMA)
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def add_task(self, task_id: str, family: str, variant: int = 1) -> None:
        self.connection.execute(
            "INSERT OR IGNORE INTO tasks(id, family, variant, created_at) VALUES (?, ?, ?, ?)",
            (task_id, family, variant, utc_now()),
        )
        self.connection.commit()

    def task_exists(self, task_id: str) -> bool:
        row = self.connection.execute("SELECT 1 FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return row is not None

    def add_episode(self, registro: Registro, features: np.ndarray) -> int:
        if not self.task_exists(registro.task_id):
            raise ValueError(f"Tarea no registrada: {registro.task_id}")
        vector = np.asarray(features, dtype=np.float32)
        cursor = self.connection.execute(
            """
            INSERT INTO episodes(
              task_id, ts, action_signature, features, outcome, error_class,
              error_detail, cause_hypothesis, verified, reward, master_tokens
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                registro.task_id,
                utc_now(),
                registro.action_signature.canonical_json(),
                vector.tobytes(),
                registro.outcome,
                registro.error_class,
                registro.error_detail,
                registro.cause_hypothesis,
                int(registro.verified_by_retry),
                registro.reward,
                registro.master_tokens,
            ),
        )
        self.connection.commit()
        return int(cursor.lastrowid)

    @staticmethod
    def _episode_from_row(row: sqlite3.Row) -> Episode:
        return Episode(
            id=int(row["id"]),
            task_id=str(row["task_id"]),
            ts=str(row["ts"]),
            action_signature=ActionSignature.from_dict(json.loads(row["action_signature"])),
            features=np.frombuffer(row["features"], dtype=np.float32).copy(),
            outcome=str(row["outcome"]),
            error_class=str(row["error_class"]),
            error_detail=str(row["error_detail"]),
            cause_hypothesis=str(row["cause_hypothesis"]),
            verified=bool(row["verified"]),
            reward=float(row["reward"]),
            master_tokens=int(row["master_tokens"]),
        )

    def get_episode(self, episode_id: int) -> Episode | None:
        row = self.connection.execute("SELECT * FROM episodes WHERE id = ?", (episode_id,)).fetchone()
        return None if row is None else self._episode_from_row(row)

    def list_episodes(self, *, task_id: str | None = None, limit: int = 1000) -> list[Episode]:
        if task_id is None:
            rows = self.connection.execute("SELECT * FROM episodes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM episodes WHERE task_id = ? ORDER BY id DESC LIMIT ?", (task_id, limit)
            ).fetchall()
        return [self._episode_from_row(row) for row in rows]

    def find_by_signature(self, action_signature: ActionSignature) -> list[Episode]:
        canonical = action_signature.canonical_json()
        rows = self.connection.execute(
            "SELECT * FROM episodes WHERE action_signature = ? ORDER BY id DESC", (canonical,)
        ).fetchall()
        return [self._episode_from_row(row) for row in rows]

    def add_lesson(self, episode_ids: list[int], rule: str, status: str) -> int:
        if status not in {"hipotesis", "verificada", "refutada"}:
            raise ValueError("Estado de lección inválido")
        cursor = self.connection.execute(
            "INSERT INTO lessons(episode_ids, rule, status, created_at) VALUES (?, ?, ?, ?)",
            (json.dumps(episode_ids), rule, status, utc_now()),
        )
        self.connection.commit()
        return int(cursor.lastrowid)

    def list_lessons(self) -> list[Lesson]:
        rows = self.connection.execute("SELECT * FROM lessons ORDER BY id DESC").fetchall()
        return [
            Lesson(
                id=int(row["id"]),
                episode_ids=json.loads(row["episode_ids"]),
                rule=str(row["rule"]),
                status=str(row["status"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def update_lesson_status(self, lesson_id: int, status: str) -> None:
        if status not in {"hipotesis", "verificada", "refutada"}:
            raise ValueError("Estado de lección inválido")
        self.connection.execute("UPDATE lessons SET status = ? WHERE id = ?", (status, lesson_id))
        self.connection.commit()

    def correct_episode(self, episode_id: int, new_cause: str) -> None:
        self.connection.execute(
            "UPDATE episodes SET cause_hypothesis = ? WHERE id = ?", (new_cause, episode_id)
        )
        self.connection.commit()

    def log_neuromod(self, values: dict[str, float]) -> None:
        self.connection.execute(
            "INSERT INTO neuromod(ts, da, ht5, ne, ach) VALUES (?, ?, ?, ?, ?)",
            (utc_now(), values["da"], values["ht5"], values["ne"], values["ach"]),
        )
        self.connection.commit()

    def latest_neuromod(self) -> dict[str, float] | None:
        row = self.connection.execute("SELECT da, ht5, ne, ach FROM neuromod ORDER BY rowid DESC LIMIT 1").fetchone()
        return None if row is None else {key: float(row[key]) for key in ("da", "ht5", "ne", "ach")}

    def add_run(
        self,
        *,
        run_id: str,
        condition: str,
        task_id: str,
        seed: int,
        success: int,
        attempts: int,
        repeated_errors: int,
        master_tokens: int,
        consult_ms: float,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO runs(
              run_id, condition, task_id, seed, success, attempts,
              repeated_errors, master_tokens, consult_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (run_id, condition, task_id, seed, success, attempts, repeated_errors, master_tokens, consult_ms),
        )
        self.connection.commit()

    def list_runs(self) -> list[Run]:
        rows = self.connection.execute("SELECT * FROM runs ORDER BY rowid").fetchall()
        return [
            Run(
                run_id=str(row["run_id"]),
                condition=str(row["condition"]),
                task_id=str(row["task_id"]),
                seed=int(row["seed"]),
                success=int(row["success"]),
                attempts=int(row["attempts"]),
                repeated_errors=int(row["repeated_errors"]),
                master_tokens=int(row["master_tokens"]),
                consult_ms=float(row["consult_ms"]),
            )
            for row in rows
        ]

    def add_learning_step(
        self,
        *,
        run_id: str,
        backend: str,
        task_id: str,
        stage: str,
        status: str,
        title: str,
        detail: str = "",
        source: str = "sistema",
        elapsed_ms: float = 0.0,
        metadata: dict[str, Any] | None = None,
    ) -> LearningStep:
        if status not in {"running", "ok", "error", "info", "warning"}:
            raise ValueError("Estado de paso no válido")
        row = self.connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM learning_steps WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        sequence = int(row[0])
        cursor = self.connection.execute(
            """
            INSERT INTO learning_steps(
              run_id, backend, task_id, sequence, stage, status, title,
              detail, source, elapsed_ms, metadata, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                backend.upper(),
                task_id,
                sequence,
                stage,
                status,
                title,
                detail,
                source,
                float(elapsed_ms),
                json.dumps(metadata or {}, ensure_ascii=False, sort_keys=True),
                utc_now(),
            ),
        )
        self.connection.commit()
        return LearningStep(
            id=int(cursor.lastrowid),
            run_id=run_id,
            backend=backend.upper(),
            task_id=task_id,
            sequence=sequence,
            stage=stage,
            status=status,
            title=title,
            detail=detail,
            source=source,
            elapsed_ms=float(elapsed_ms),
            episode_id=None,
            metadata=metadata or {},
            created_at=utc_now(),
        )

    def list_learning_steps(
        self,
        *,
        backend: str | None = None,
        run_id: str | None = None,
        limit: int = 100,
    ) -> list[LearningStep]:
        clauses: list[str] = []
        values: list[Any] = []
        if backend is not None:
            clauses.append("backend = ?")
            values.append(backend.upper())
        if run_id is not None:
            clauses.append("run_id = ?")
            values.append(run_id)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        values.append(limit)
        rows = self.connection.execute(
            f"SELECT * FROM learning_steps{where} ORDER BY id DESC LIMIT ?",
            values,
        ).fetchall()
        return [
            LearningStep(
                id=int(row["id"]),
                run_id=str(row["run_id"]),
                backend=str(row["backend"]),
                task_id=str(row["task_id"]),
                sequence=int(row["sequence"]),
                stage=str(row["stage"]),
                status=str(row["status"]),
                title=str(row["title"]),
                detail=str(row["detail"]),
                source=str(row["source"]),
                elapsed_ms=float(row["elapsed_ms"]),
                episode_id=None if row["episode_id"] is None else int(row["episode_id"]),
                metadata=json.loads(row["metadata"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def attach_learning_steps(self, *, run_id: str, episode_id: int) -> None:
        self.connection.execute(
            "UPDATE learning_steps SET episode_id = ? WHERE run_id = ? AND episode_id IS NULL",
            (episode_id, run_id),
        )
        self.connection.commit()

    def add_contribution(
        self,
        *,
        episode_id: int,
        agent: str,
        model: str,
        kind: str,
        external_id: str | None,
        prompt: str,
        detail: str,
        evidence: dict[str, Any] | None = None,
    ) -> Contribution:
        cursor = self.connection.execute(
            """
            INSERT INTO contributions(
              episode_id, agent, model, kind, external_id, prompt, detail, evidence, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                episode_id,
                agent,
                model,
                kind,
                external_id,
                prompt,
                detail,
                json.dumps(evidence or {}, ensure_ascii=False, sort_keys=True),
                utc_now(),
            ),
        )
        self.connection.commit()
        return Contribution(
            id=int(cursor.lastrowid),
            episode_id=episode_id,
            agent=agent,
            model=model,
            kind=kind,
            external_id=external_id,
            prompt=prompt,
            detail=detail,
            evidence=evidence or {},
            created_at=utc_now(),
        )

    def find_contribution(self, external_id: str) -> Contribution | None:
        row = self.connection.execute(
            "SELECT * FROM contributions WHERE external_id = ?",
            (external_id,),
        ).fetchone()
        if row is None:
            return None
        return Contribution(
            id=int(row["id"]),
            episode_id=int(row["episode_id"]),
            agent=str(row["agent"]),
            model=str(row["model"]),
            kind=str(row["kind"]),
            external_id=str(row["external_id"]),
            prompt=str(row["prompt"]),
            detail=str(row["detail"]),
            evidence=json.loads(row["evidence"]),
            created_at=str(row["created_at"]),
        )

    def list_contributions(self, *, episode_id: int | None = None, limit: int = 100) -> list[Contribution]:
        if episode_id is None:
            rows = self.connection.execute(
                "SELECT * FROM contributions ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM contributions WHERE episode_id = ? ORDER BY id DESC LIMIT ?",
                (episode_id, limit),
            ).fetchall()
        return [
            Contribution(
                id=int(row["id"]),
                episode_id=int(row["episode_id"]),
                agent=str(row["agent"]),
                model=str(row["model"]),
                kind=str(row["kind"]),
                external_id=None if row["external_id"] is None else str(row["external_id"]),
                prompt=str(row["prompt"]),
                detail=str(row["detail"]),
                evidence=json.loads(row["evidence"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def add_question(
        self,
        *,
        question_id: str,
        backend: str,
        question: str,
        reason: str,
        priority: str,
        kind: str,
        episode_id: int | None = None,
        curriculum_id: str | None = None,
    ) -> bool:
        cursor = self.connection.execute(
            """
            INSERT OR IGNORE INTO questions(
              id, backend, question, reason, priority, kind, status,
              episode_id, curriculum_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?, ?)
            """,
            (question_id, backend.upper(), question, reason, priority, kind, episode_id, curriculum_id, utc_now()),
        )
        self.connection.commit()
        return cursor.rowcount == 1

    def list_questions(self, backend: str, *, status: str = "open", limit: int = 50) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM questions WHERE backend = ? AND status = ? ORDER BY CASE priority WHEN 'alta' THEN 0 ELSE 1 END, id LIMIT ?",
            (backend.upper(), status, limit),
        ).fetchall()
        return [dict(row) for row in rows]

    def resolve_question(self, backend: str, question_id: str) -> bool:
        cursor = self.connection.execute(
            "UPDATE questions SET status = 'resolved', resolved_at = ? WHERE id = ? AND backend = ?",
            (utc_now(), question_id, backend.upper()),
        )
        self.connection.commit()
        return cursor.rowcount == 1

    def add_mutation(
        self,
        *,
        mutation_id: str,
        backend: str,
        kind: str,
        title: str,
        hypothesis: str,
        params: dict[str, Any],
        evidence: dict[str, Any] | None = None,
        after_episode_id: int | None = None,
        status: str = "proposed",
    ) -> bool:
        cursor = self.connection.execute(
            """
            INSERT OR IGNORE INTO architecture_mutations(
              id, backend, kind, title, hypothesis, params, status, evidence,
              after_episode_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mutation_id, backend.upper(), kind, title, hypothesis,
                json.dumps(params, ensure_ascii=False, sort_keys=True), status,
                json.dumps(evidence or {}, ensure_ascii=False, sort_keys=True),
                after_episode_id, utc_now(),
            ),
        )
        self.connection.commit()
        return cursor.rowcount == 1

    def list_mutations(self, backend: str, *, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM architecture_mutations WHERE backend = ? ORDER BY id LIMIT ?",
            (backend.upper(), limit),
        ).fetchall()
        return [
            {
                **dict(row),
                "params": json.loads(row["params"]),
                "evidence": json.loads(row["evidence"]),
            }
            for row in rows
        ]

    def get_mutation(self, backend: str, mutation_id: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM architecture_mutations WHERE id = ? AND backend = ?",
            (mutation_id, backend.upper()),
        ).fetchone()
        if row is None:
            return None
        return {**dict(row), "params": json.loads(row["params"]), "evidence": json.loads(row["evidence"])}

    def update_mutation(
        self,
        backend: str,
        mutation_id: str,
        *,
        status: str,
        evidence: dict[str, Any] | None = None,
        applied_at: str | None = None,
    ) -> bool:
        current = self.get_mutation(backend, mutation_id)
        if current is None:
            return False
        payload = evidence if evidence is not None else current["evidence"]
        cursor = self.connection.execute(
            "UPDATE architecture_mutations SET status = ?, evidence = ?, applied_at = COALESCE(?, applied_at) WHERE id = ? AND backend = ?",
            (status, json.dumps(payload, ensure_ascii=False, sort_keys=True), applied_at, mutation_id, backend.upper()),
        )
        self.connection.commit()
        return cursor.rowcount == 1

    def get_architecture_state(self, backend: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM architecture_state WHERE backend = ?",
            (backend.upper(),),
        ).fetchone()
        if row is None:
            return None
        return {**dict(row), "profile": json.loads(row["profile"])}

    def set_architecture_state(
        self,
        backend: str,
        *,
        version: int,
        kc_added: int,
        kc_per_pattern: int,
        profile: dict[str, Any],
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO architecture_state(backend, version, kc_added, kc_per_pattern, profile, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(backend) DO UPDATE SET
              version=excluded.version, kc_added=excluded.kc_added,
              kc_per_pattern=excluded.kc_per_pattern, profile=excluded.profile,
              updated_at=excluded.updated_at
            """,
            (backend.upper(), int(version), int(kc_added), int(kc_per_pattern), json.dumps(profile, ensure_ascii=False, sort_keys=True), utc_now()),
        )
        self.connection.commit()

    def add_architecture_benchmark(self, *, backend: str, mutation_id: str, evidence: dict[str, Any]) -> str:
        sha256 = str(evidence["benchmark_sha256"])
        self.connection.execute(
            """
            INSERT OR IGNORE INTO architecture_benchmarks(sha256, backend, mutation_id, evidence, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (sha256, backend.upper(), mutation_id, json.dumps(evidence, ensure_ascii=False, sort_keys=True), utc_now()),
        )
        self.connection.commit()
        return sha256

    def get_architecture_benchmark(self, backend: str, sha256: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT evidence FROM architecture_benchmarks WHERE sha256 = ? AND backend = ?",
            (str(sha256), backend.upper()),
        ).fetchone()
        return json.loads(row["evidence"]) if row else None

    def add_master_run(self, *, run_id: str, task_id: str, prompt: str, provider: str, model: str, status: str = "pending") -> None:
        self.connection.execute(
            "INSERT INTO master_runs(id, task_id, prompt, provider, model, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (run_id, task_id, prompt, provider, model, status, utc_now()),
        )
        self.connection.commit()

    def update_master_run(self, run_id: str, **fields: Any) -> None:
        allowed = {"status", "image", "blend", "script", "explanation", "error", "rating"}
        if not fields or not set(fields).issubset(allowed):
            raise ValueError("Campos no válidos para master_runs")
        assignments = ", ".join(f"{key} = ?" for key in fields)
        self.connection.execute(f"UPDATE master_runs SET {assignments} WHERE id = ?", (*fields.values(), run_id))
        self.connection.commit()

    @staticmethod
    def _master_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": str(row["id"]),
            "task_id": str(row["task_id"]),
            "prompt": str(row["prompt"]),
            "provider": str(row["provider"]),
            "model": str(row["model"]),
            "status": str(row["status"]),
            "image": row["image"],
            "blend": row["blend"],
            "script": row["script"],
            "explanation": row["explanation"],
            "error": row["error"],
            "rating": row["rating"],
            "created_at": str(row["created_at"]),
        }

    def list_master_runs(self, *, task_id: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        if task_id:
            rows = self.connection.execute("SELECT * FROM master_runs WHERE task_id = ? ORDER BY rowid DESC LIMIT ?", (task_id, limit)).fetchall()
        else:
            rows = self.connection.execute("SELECT * FROM master_runs ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()
        return [self._master_dict(row) for row in rows]

    def latest_master_run(self, task_id: str, *, rating: int | None = None) -> dict[str, Any] | None:
        if rating is None:
            row = self.connection.execute("SELECT * FROM master_runs WHERE task_id = ? ORDER BY rowid DESC LIMIT 1", (task_id,)).fetchone()
        else:
            row = self.connection.execute("SELECT * FROM master_runs WHERE task_id = ? AND rating = ? ORDER BY rowid DESC LIMIT 1", (task_id, rating)).fetchone()
        return None if row is None else self._master_dict(row)

    def add_feedback(self, *, target: str, run_id: str, rating: int) -> None:
        if target not in {"master", "student"} or rating not in {-1, 1}:
            raise ValueError("Calificación no válida")
        self.connection.execute(
            "INSERT INTO feedback(target, run_id, rating, created_at) VALUES (?, ?, ?, ?)",
            (target, run_id, rating, utc_now()),
        )
        if target == "master":
            self.connection.execute("UPDATE master_runs SET rating = ? WHERE id = ?", (rating, run_id))
        self.connection.commit()

    def list_feedback(self, *, target: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        if target:
            rows = self.connection.execute("SELECT * FROM feedback WHERE target = ? ORDER BY id DESC LIMIT ?", (target, limit)).fetchall()
        else:
            rows = self.connection.execute("SELECT * FROM feedback ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": int(row["id"]), "target": str(row["target"]), "run_id": str(row["run_id"]), "rating": int(row["rating"]), "created_at": str(row["created_at"])} for row in rows]
