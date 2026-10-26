# On importe tous les modèles ici : imports plus courts ailleurs ("from app.models import Ticket")
# et garantie que toutes les tables sont enregistrées dans Base.metadata avant create_all().
from app.models.comment import Comment
from app.models.ticket import Ticket, TicketPriority, TicketStatus
from app.models.user import Role, User

# Noms publics exportés par le package.
__all__ = ["Comment", "Role", "Ticket", "TicketPriority", "TicketStatus", "User"]
