"""Durable PostgreSQL checkpoint persistence for LangGraph agent runs."""

from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from shared.database.models import AgentCheckpoint, AgentRun


def save_checkpoint(
    db: Session,
    agent_run_id: UUID,
    node_name: str,
    state: dict,
    parent_checkpoint_id: str | None = None,
) -> str:
    """Persist agent state snapshot to PostgreSQL agent_checkpoints table."""
    checkpoint_id = str(uuid4())
    db.add(
        AgentCheckpoint(
            agent_run_id=agent_run_id,
            thread_id=str(agent_run_id),
            checkpoint_id=checkpoint_id,
            parent_checkpoint_id=parent_checkpoint_id,
            node_name=node_name,
            state_json=state,
        )
    )
    run = db.query(AgentRun).filter(AgentRun.id == agent_run_id).first()
    if run:
        run.current_node = node_name
        run.iteration_count = int(state.get("iteration_count", run.iteration_count))
    db.commit()
    return checkpoint_id


def load_latest_checkpoint(db: Session, agent_run_id: UUID) -> dict | None:
    """Load the most recent persisted state snapshot for an agent run."""
    cp = (
        db.query(AgentCheckpoint)
        .filter(AgentCheckpoint.agent_run_id == agent_run_id)
        .order_by(AgentCheckpoint.created_at.desc())
        .first()
    )
    return dict(cp.state_json) if cp else None
