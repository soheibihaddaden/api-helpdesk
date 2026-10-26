import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Imports pour le typage uniquement (évitent les imports circulaires).
if TYPE_CHECKING:
    from app.models.comment import Comment
    from app.models.user import User


# Statuts d'un ticket. Les passages autorisés de l'un à l'autre sont définis dans
# app/services/ticket_rules.py (la "machine à états").
class TicketStatus(str, enum.Enum):
    # Nouveau ticket, personne ne s'en occupe encore.
    OPEN = "open"
    # Un technicien travaille dessus.
    IN_PROGRESS = "in_progress"
    # Le technicien pense avoir résolu le problème.
    RESOLVED = "resolved"
    # Terminé définitivement.
    CLOSED = "closed"


# Priorités. ATTENTION À L'ORDRE : dans PostgreSQL, les valeurs d'un type ENUM sont triées dans
# l'ordre où elles ont été déclarées (et non par ordre alphabétique). Ainsi
# ORDER BY priority DESC donne : urgent, high, medium, low. On s'en sert pour lister les tickets.
class TicketPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


# Petite fonction réutilisée par les deux colonnes Enum : stocker les valeurs ("open")
# et non les noms des membres ("OPEN").
def enum_values(enum_class: type[enum.Enum]) -> list[str]:
    return [member.value for member in enum_class]


# Un ticket de support.
class Ticket(Base):
    __tablename__ = "tickets"

    # Clé primaire.
    id: Mapped[int] = mapped_column(primary_key=True)
    # Titre court du problème (ex. "Imprimante du 2e étage en panne").
    title: Mapped[str] = mapped_column(String(200))
    # Description détaillée.
    description: Mapped[str] = mapped_column(Text)

    # Statut : "open" à la création ; indexé car c'est le filtre le plus utilisé.
    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus, name="ticket_status", values_callable=enum_values),
        default=TicketStatus.OPEN,
        index=True,
    )
    # Priorité : "medium" par défaut.
    priority: Mapped[TicketPriority] = mapped_column(
        Enum(TicketPriority, name="ticket_priority", values_callable=enum_values),
        default=TicketPriority.MEDIUM,
        index=True,
    )

    # Auteur du ticket.
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    # Technicien assigné (NULL tant que personne n'a pris le ticket).
    # ondelete="SET NULL" : si le technicien est supprimé, le ticket redevient non assigné.
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )

    # Date de création.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # Date de dernière modification (mise à jour automatiquement à chaque UPDATE).
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # Date de clôture (NULL tant que le ticket n'est pas fermé).
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Deux clés étrangères vers users : on précise laquelle sert à chaque relation.
    creator: Mapped["User"] = relationship(foreign_keys=[creator_id])
    assignee: Mapped["User | None"] = relationship(foreign_keys=[assignee_id])

    # Les commentaires du ticket, déjà triés du plus ancien au plus récent.
    # order_by : l'ordre est appliqué chaque fois que SQLAlchemy charge la liste.
    # cascade="all, delete-orphan" : supprimer le ticket supprime ses commentaires.
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="ticket",
        order_by="Comment.created_at, Comment.id",
        cascade="all, delete-orphan",
    )
