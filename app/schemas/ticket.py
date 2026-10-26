from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.ticket import TicketPriority, TicketStatus
from app.schemas.comment import CommentRead


# Corps de POST /tickets.
class TicketCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=1, max_length=10000)
    # Priorité facultative : "medium" par défaut.
    priority: TicketPriority = TicketPriority.MEDIUM


# Corps de POST /tickets/{id}/assign : à quel technicien confier le ticket.
class TicketAssign(BaseModel):
    technician_id: int


# Corps de POST /tickets/{id}/status : le nouveau statut demandé.
class TicketStatusUpdate(BaseModel):
    status: TicketStatus


# Un ticket dans une LISTE (sans ses commentaires, pour garder les listes légères).
class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    status: TicketStatus
    priority: TicketPriority
    creator_id: int
    assignee_id: int | None
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None


# Un ticket en DÉTAIL : tout TicketRead (par héritage) + la liste de ses commentaires.
# Schéma IMBRIQUÉ : Pydantic convertit chaque objet Comment de ticket.comments en CommentRead.
class TicketDetail(TicketRead):
    comments: list[CommentRead]


# Réponse PAGINÉE de GET /tickets : en plus des éléments de la page, on renvoie le total.
# Le client peut ainsi afficher "page 2 sur 7" ou savoir s'il reste des pages à charger.
class TicketPage(BaseModel):
    # Les tickets de la page demandée.
    items: list[TicketRead]
    # Nombre TOTAL de tickets correspondant aux filtres (toutes pages confondues).
    total: int
    # Rappel des paramètres de pagination utilisés.
    skip: int
    limit: int
