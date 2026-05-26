from sqlalchemy import text
from sqlalchemy.engine import Engine


def sync_schema(engine: Engine) -> None:
    statements = [
        """
        ALTER TABLE retrieval_logs
        ADD COLUMN IF NOT EXISTS query TEXT NOT NULL DEFAULT ''
        """,
        """
        ALTER TABLE retrieval_logs
        ADD COLUMN IF NOT EXISTS top_k INTEGER NOT NULL DEFAULT 0
        """,
        """
        ALTER TABLE retrieval_logs
        ADD COLUMN IF NOT EXISTS source_ids TEXT NOT NULL DEFAULT '[]'
        """,
        """
        ALTER TABLE retrieval_logs
        ADD COLUMN IF NOT EXISTS scores TEXT NOT NULL DEFAULT '[]'
        """,
        """
        ALTER TABLE retrieval_logs
        ADD COLUMN IF NOT EXISTS embedding_provider VARCHAR(32) NOT NULL DEFAULT 'unknown'
        """,
        """
        ALTER TABLE retrieval_logs
        ADD COLUMN IF NOT EXISTS latency_ms INTEGER NOT NULL DEFAULT 0
        """,
        """
        ALTER TABLE conversations
        ADD COLUMN IF NOT EXISTS guardrail_stage VARCHAR(32) NOT NULL DEFAULT 'none'
        """,
        """
        ALTER TABLE conversations
        ADD COLUMN IF NOT EXISTS guardrail_action VARCHAR(32) NOT NULL DEFAULT 'allow'
        """,
        """
        ALTER TABLE conversations
        ADD COLUMN IF NOT EXISTS guardrail_reason VARCHAR(64) NOT NULL DEFAULT ''
        """,
        """
        ALTER TABLE conversations
        ADD COLUMN IF NOT EXISTS guardrail_risk_level VARCHAR(16) NOT NULL DEFAULT 'low'
        """,
    ]

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
