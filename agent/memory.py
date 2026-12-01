from database import SessionLocal
from models.conversation import Conversation


def save_exchange(user_id: int, message: str, answer: str):
    with SessionLocal.begin() as db:
        db.add_all([
            Conversation(user_id=user_id, role="human", content=message),
            Conversation(user_id=user_id, role="assistant", content=answer),
        ])


def load_history(user_id: int, limit: int = 10):
    with SessionLocal() as db:
        messages = (
            db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .order_by(Conversation.created_at.desc(), Conversation.id.desc())
            .limit(limit)
            .all()
        )
        return [{"role": m.role, "content": m.content} for m in reversed(messages)]
