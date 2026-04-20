"""CVE Dataset — SQLite-backed storage and querying for the CVE collection.

Supports local development with SQLite and can be swapped to PostgreSQL
for deployed environments.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import aiosqlite

from crucible_core.schemas.cve import CVEEntry, Severity

logger = logging.getLogger(__name__)

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS cves (
    cve_id TEXT PRIMARY KEY,
    cwe_ids TEXT NOT NULL DEFAULT '[]',
    severity TEXT NOT NULL,
    cvss_score REAL,
    description TEXT NOT NULL DEFAULT '',
    affected_repo TEXT NOT NULL DEFAULT '',
    affected_versions TEXT NOT NULL DEFAULT '[]',
    language TEXT NOT NULL DEFAULT 'other',
    owasp_category TEXT,
    fix_commit TEXT,
    advisory_url TEXT,
    published_date TEXT,
    detection_difficulty TEXT,
    tags TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT '',
    has_code INTEGER NOT NULL DEFAULT 0,
    data TEXT NOT NULL DEFAULT '{}'
)
"""

_CREATE_INDEX_SEVERITY = "CREATE INDEX IF NOT EXISTS idx_cves_severity ON cves(severity)"
_CREATE_INDEX_LANGUAGE = "CREATE INDEX IF NOT EXISTS idx_cves_language ON cves(language)"
_CREATE_INDEX_HAS_CODE = "CREATE INDEX IF NOT EXISTS idx_cves_has_code ON cves(has_code)"


class CVEDataset:
    """Manages the CVE dataset with SQLite storage and file-based code storage.

    Each CVE's metadata is stored in SQLite for fast querying. The actual
    vulnerable/patched code files are stored on disk under data_dir/cve_id/.

    Usage:
        dataset = CVEDataset(db_path="data/crucible.db", data_dir="data/cves")
        await dataset.initialize()
        await dataset.upsert(entry)
        entries = await dataset.query(severity="HIGH", language="python")
    """

    def __init__(self, db_path: str = "data/crucible.db", data_dir: str = "data/cves") -> None:
        self._db_path = db_path
        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    async def initialize(self) -> None:
        """Create tables and indexes if they don't exist."""
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(_CREATE_TABLE)
            await db.execute(_CREATE_INDEX_SEVERITY)
            await db.execute(_CREATE_INDEX_LANGUAGE)
            await db.execute(_CREATE_INDEX_HAS_CODE)
            await db.commit()
        logger.info(f"CVE dataset initialized at {self._db_path}")

    def _save_code_files(self, entry: CVEEntry) -> None:
        """Save vulnerable and patched code files to disk."""
        cve_dir = self._data_dir / entry.cve_id
        cve_dir.mkdir(parents=True, exist_ok=True)

        # Save metadata
        metadata = entry.model_dump(exclude={"vulnerable_files", "patched_files"})
        metadata["published_date"] = str(metadata.get("published_date", ""))
        (cve_dir / "metadata.json").write_text(json.dumps(metadata, indent=2, default=str))

        # Save vulnerable files
        vuln_dir = cve_dir / "vulnerable"
        vuln_dir.mkdir(parents=True, exist_ok=True)
        for vf in entry.vulnerable_files:
            file_path = vuln_dir / vf.path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(vf.content)

        # Save patched files
        patch_dir = cve_dir / "patched"
        patch_dir.mkdir(parents=True, exist_ok=True)
        for pf in entry.patched_files:
            file_path = patch_dir / pf.path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(pf.content)

        # Save patch diff
        if entry.patch_diff:
            (cve_dir / "patch.diff").write_text(entry.patch_diff)

    async def upsert(self, entry: CVEEntry) -> None:
        """Insert or update a CVE entry."""
        has_code = len(entry.vulnerable_files) > 0 or len(entry.patched_files) > 0

        if has_code:
            self._save_code_files(entry)

        # Store full entry as JSON for fields not in columns
        full_data = entry.model_dump(exclude={"vulnerable_files", "patched_files"})

        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(
                """
                INSERT OR REPLACE INTO cves
                (cve_id, cwe_ids, severity, cvss_score, description, affected_repo,
                 affected_versions, language, owasp_category, fix_commit, advisory_url,
                 published_date, detection_difficulty, tags, source, has_code, data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.cve_id,
                    json.dumps(entry.cwe_ids),
                    entry.severity.value,
                    entry.cvss_score,
                    entry.description,
                    entry.affected_repo,
                    json.dumps(entry.affected_versions),
                    entry.language.value,
                    entry.owasp_category,
                    entry.fix_commit,
                    entry.advisory_url,
                    str(entry.published_date) if entry.published_date else None,
                    entry.detection_difficulty,
                    json.dumps(entry.tags),
                    entry.source,
                    1 if has_code else 0,
                    json.dumps(full_data, default=str),
                ),
            )
            await db.commit()

    async def get(self, cve_id: str) -> CVEEntry | None:
        """Get a single CVE entry by ID, including code files from disk."""
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT * FROM cves WHERE cve_id = ?", (cve_id,)) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return self._row_to_entry(dict(row))

    def _row_to_entry(self, row: dict) -> CVEEntry:
        """Convert a database row to a CVEEntry, loading code from disk if available."""
        data = json.loads(row.get("data", "{}"))
        entry = CVEEntry(
            cve_id=row["cve_id"],
            cwe_ids=json.loads(row.get("cwe_ids", "[]")),
            severity=Severity(row["severity"]),
            cvss_score=row.get("cvss_score"),
            description=row.get("description", ""),
            affected_repo=row.get("affected_repo", ""),
            affected_versions=json.loads(row.get("affected_versions", "[]")),
            language=row.get("language", "other"),
            owasp_category=row.get("owasp_category"),
            fix_commit=row.get("fix_commit"),
            advisory_url=row.get("advisory_url"),
            detection_difficulty=row.get("detection_difficulty"),
            tags=json.loads(row.get("tags", "[]")),
            source=row.get("source", ""),
        )

        # Load code files from disk if available
        cve_dir = self._data_dir / entry.cve_id
        if cve_dir.exists():
            # Load vulnerable files
            vuln_dir = cve_dir / "vulnerable"
            if vuln_dir.exists():
                from crucible_core.schemas.cve import VulnerableFile

                for file_path in vuln_dir.rglob("*"):
                    if file_path.is_file():
                        rel_path = str(file_path.relative_to(vuln_dir))
                        entry.vulnerable_files.append(
                            VulnerableFile(path=rel_path, content=file_path.read_text())
                        )

            # Load patched files
            patch_dir = cve_dir / "patched"
            if patch_dir.exists():
                from crucible_core.schemas.cve import PatchedFile

                for file_path in patch_dir.rglob("*"):
                    if file_path.is_file():
                        rel_path = str(file_path.relative_to(patch_dir))
                        entry.patched_files.append(
                            PatchedFile(path=rel_path, content=file_path.read_text())
                        )

            # Load patch diff
            diff_path = cve_dir / "patch.diff"
            if diff_path.exists():
                entry.patch_diff = diff_path.read_text()

        return entry

    async def query(
        self,
        *,
        severity: str | None = None,
        language: str | None = None,
        cwe_id: str | None = None,
        has_code: bool | None = None,
        source: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[CVEEntry]:
        """Query CVE entries with optional filters."""
        conditions: list[str] = []
        params: list[str | int] = []

        if severity:
            conditions.append("severity = ?")
            params.append(severity.upper())
        if language:
            conditions.append("language = ?")
            params.append(language.lower())
        if cwe_id:
            conditions.append("cwe_ids LIKE ?")
            params.append(f"%{cwe_id}%")
        if has_code is not None:
            conditions.append("has_code = ?")
            params.append(1 if has_code else 0)
        if source:
            conditions.append("source = ?")
            params.append(source)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM cves {where_clause} ORDER BY cvss_score DESC NULLS LAST LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(sql, params) as cursor:
                rows = await cursor.fetchall()
                return [self._row_to_entry(dict(row)) for row in rows]

    async def count(self, *, severity: str | None = None, language: str | None = None, has_code: bool | None = None) -> int:
        """Count CVE entries matching filters."""
        conditions: list[str] = []
        params: list[str | int] = []

        if severity:
            conditions.append("severity = ?")
            params.append(severity.upper())
        if language:
            conditions.append("language = ?")
            params.append(language.lower())
        if has_code is not None:
            conditions.append("has_code = ?")
            params.append(1 if has_code else 0)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT COUNT(*) FROM cves {where_clause}"

        async with aiosqlite.connect(self._db_path) as db:
            async with db.execute(sql, params) as cursor:
                row = await cursor.fetchone()
                return row[0] if row else 0

    async def stats(self) -> dict:
        """Get dataset statistics — counts by severity, language, CWE, etc."""
        async with aiosqlite.connect(self._db_path) as db:
            total = 0
            async with db.execute("SELECT COUNT(*) FROM cves") as cursor:
                row = await cursor.fetchone()
                total = row[0] if row else 0

            with_code = 0
            async with db.execute("SELECT COUNT(*) FROM cves WHERE has_code = 1") as cursor:
                row = await cursor.fetchone()
                with_code = row[0] if row else 0

            by_severity: dict[str, int] = {}
            async with db.execute("SELECT severity, COUNT(*) FROM cves GROUP BY severity") as cursor:
                async for row in cursor:
                    by_severity[row[0]] = row[1]

            by_language: dict[str, int] = {}
            async with db.execute("SELECT language, COUNT(*) FROM cves GROUP BY language") as cursor:
                async for row in cursor:
                    by_language[row[0]] = row[1]

            by_source: dict[str, int] = {}
            async with db.execute("SELECT source, COUNT(*) FROM cves GROUP BY source") as cursor:
                async for row in cursor:
                    by_source[row[0]] = row[1]

            return {
                "total": total,
                "with_code": with_code,
                "by_severity": by_severity,
                "by_language": by_language,
                "by_source": by_source,
            }
