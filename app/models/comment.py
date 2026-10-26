from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Imports pour le typage uniquement.
if TYPE_CHECKING:
    from app.models.ticket import Ticket
    from app.models.user import User


# Un commentaire : un message dans la conversation d'un ticket (question, réponse, compte-rendu...).
class Comment(Base):
    __tablename__ = "comments"

    # Clé primaire.
    id: Mapped[int] = mapped_column(primary_key=True)
    # Ticket commenté. ondelete="CASCADE" : supprimé avec le ticket.
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True
    )
    # Auteur du commentaire.
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # Texte du commentaire (longueur libre).
    content: Mapped[str] = mapped_column(Text)
    # Date du commentaire.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relation inverse de Ticket.comments.
    ticket: Mapped["Ticket"] = relationship(back_populates="comments")
    # L'auteur (relation à sens unique).
    author: Mapped["User"] = relationship()
