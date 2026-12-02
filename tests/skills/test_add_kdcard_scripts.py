import json
import subprocess
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from step2quant.core.models import Base
from step2quant.knowledge import repository as repo
from step2quant.knowledge import service

ROOT = Path(__file__).resolve().parents[2]


def _db_url(postgresql) -> str:
    return (
        f"postgresql+psycopg://{postgresql.info.user}:@"
        f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    )


def test_kdcard_context_outputs_compact_json(postgresql):
    db_url = _db_url(postgresql)
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        service.seed_default_card_types(session)
        repo.create_domain(
            session, slug="quant-strategy", name="量化策略", description=None, sort_order=0
        )
        session.commit()

    result = subprocess.run(
        [
            "uv",
            "run",
            "python",
            "skills/add-kdcard/scripts/kdcard_context.py",
            "--db-url",
            db_url,
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )

    payload = json.loads(result.stdout)
    assert sorted(payload) == ["domains", "topics", "types"]
    assert "量化策略" in payload["domains"]
    assert "basic" in payload["types"]


def test_import_kdcard_dry_run_materializes_tree(tmp_path):
    body = tmp_path / "body.md"
    body.write_text("# 测试卡\n\nbody", encoding="utf-8")
    root = tmp_path / "tree"

    result = subprocess.run(
        [
            "uv",
            "run",
            "python",
            "skills/add-kdcard/scripts/import_kdcard.py",
            "--root",
            str(root),
            "--domain",
            "量化策略",
            "--topic",
            "测试主题",
            "--title",
            "测试卡",
            "--body-file",
            str(body),
            "--dry-run",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr
    target = root / "量化策略" / "测试主题" / "测试卡.md"
    assert target.exists()
    assert "dry_run: true" in result.stdout
    assert "created_file:" in result.stdout
