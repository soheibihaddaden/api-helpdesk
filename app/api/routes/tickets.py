from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
# func.count() : COUNT(*) en SQL.
from sqlalchemy import func, select
# selectinload : charger une relation (ici les commentaires) en une requête groupée.
from sqlalchemy.orm import Session, selectinload

from app.api.deps import CurrentUser, SessionDep, StaffUser, get_current_user
from app.models import Comment, Role, Ticket, TicketPriority, TicketStatus, User
from app.schemas.comment import CommentCreate, CommentRead
from app.schemas.ticket import (
    TicketAssign,
    TicketCreate,
    TicketDetail,
    TicketPage,
    TicketRead,
    TicketStatusUpdate,
)
from app.services.ticket_rules import (
    can_change_status,
    can_view,
    is_staff,
    is_transition_allowed,
)

# Toutes les routes exigent d'être connecté.
router = APIRouter(
    prefix="/tickets",
    tags=["Tickets"],
    dependencies=[Depends(get_current_user)],
)


# Récupère un ticket que l'utilisateur a le droit de voir, sinon 404.
# Les paramètres après "*" doivent être nommés à l'appel : get_visible_ticket(..., lock=True).
def get_visible_ticket(
    db: Session,
    ticket_id: int,
    user: User,
    *,
    with_comments: bool = False,
    lock: bool = False,
) -> Ticket:
    # options=[selectinload(...)] : charger les commentaires en même temps que le ticket.
    # Sans ça, ils seraient chargés plus tard, au premier accès à ticket.comments ("lazy loading").
    # Sur une LISTE de 50 tickets, le chargement paresseux ferait 1 + 50 requêtes : c'est le
    # fameux problème "N+1". selectinload le règle avec une seule requête supplémentaire (... WHERE ticket_id IN (...)).
    options = [selectinload(Ticket.comments)] if with_comments else []
    # with_for_update=lock : SELECT ... FOR UPDATE si on s'apprête à modifier le ticket.
    ticket = db.get(Ticket, ticket_id, options=options, with_for_update=lock)
    # On répond 404 (et non 403) quand l'utilisateur n'a pas le droit de voir le ticket :
    # ainsi, il ne peut même pas savoir si le ticket n°42 existe. (Le projet congés, lui,
    # répond 403 : les deux choix existent, celui-ci révèle moins d'informations.)
    if ticket is None or not can_view(user, ticket):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket introuvable")
    return ticket


# POST /tickets : n'importe quel utilisateur connecté ouvre un ticket.
@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(ticket_in: TicketCreate, db: SessionDep, current_user: CurrentUser):
    # Statut "open" et aucun technicien assigné : valeurs par défaut du modèle.
    ticket = Ticket(**ticket_in.model_dump(), creator_id=current_user.id)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


# GET /tickets : liste filtrable et paginée, avec le total.
@router.get("", response_model=TicketPage)
def list_tickets(
    db: SessionDep,
    current_user: CurrentUser,
    # ?status=open (alias car "status" est déjà le nom du module de codes HTTP).
    status_filter: Annotated[TicketStatus | None, Query(alias="status")] = None,
    # ?priority=urgent
    priority: TicketPriority | None = None,
    # ?assignee_id=3 : les tickets d'un technicien donné.
    assignee_id: int | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    query = select(Ticket)
    # Un simple utilisateur ne voit que ses propres tickets ; l'équipe support voit tout.
    if not is_staff(current_user):
        query = query.where(Ticket.creator_id == current_user.id)
    # Chaque filtre fourni ajoute une condition (reliées par AND).
    if status_filter is not None:
        query = query.where(Ticket.status == status_filter)
    if priority is not None:
        query = query.where(Ticket.priority == priority)
    if assignee_id is not None:
        query = query.where(Ticket.assignee_id == assignee_id)

    # TOTAL : on compte les lignes de la requête filtrée, AVANT la pagination.
    # query.subquery() transforme la requête en sous-requête :
    # SELECT count(*) FROM (SELECT ... FROM tickets WHERE ...) AS anon
    total = db.scalar(select(func.count()).select_from(query.subquery()))

    # PAGE : tri puis OFFSET/LIMIT. Tri par priorité décroissante (urgent d'abord, grâce à
    # l'ordre de déclaration de l'ENUM PostgreSQL), puis du plus récent au plus ancien.
    page_query = (
        query.order_by(Ticket.priority.desc(), Ticket.created_at.desc(), Ticket.id.desc())
        .offset(skip)
        .limit(limit)
    )
    items = db.scalars(page_query).all()
    # Un dict : FastAPI le valide avec response_model (TicketPage) et convertit chaque
    # objet Ticket de "items" en TicketRead.
    return {"items": items, "total": total, "skip": skip, "limit": limit}


# GET /tickets/{ticket_id} : le détail, avec la conversation (commentaires).
@router.get("/{ticket_id}", response_model=TicketDetail)
def read_ticket(ticket_id: int, db: SessionDep, current_user: CurrentUser):
    return get_visible_ticket(db, ticket_id, current_user, with_comments=True)


# POST /tickets/{ticket_id}/assign : confier le ticket à un technicien (équipe support uniquement).
@router.post("/{ticket_id}/assign", response_model=TicketRead)
def assign_ticket(ticket_id: int, assign_in: TicketAssign, db: SessionDep, staff: StaffUser):
    ticket = get_visible_ticket(db, ticket_id, staff, lock=True)
    # Un ticket fermé est archivé : on ne le réassigne plus.
    if ticket.status == TicketStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Un ticket fermé ne peut plus être assigné"
        )
    # Un technicien peut seulement se l'assigner à LUI-MÊME ("je prends") ;
    # l'admin, lui, répartit le travail entre les techniciens.
    if staff.role == Role.TECHNICIAN and assign_in.technician_id != staff.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Un technicien ne peut assigner un ticket qu'à lui-même",
        )
    # La personne choisie doit exister, être active, et avoir le rôle technicien.
    technician = db.get(User, assign_in.technician_id)
    if technician is None or technician.role != Role.TECHNICIAN or not technician.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="technician_id doit désigner un technicien actif",
        )
    ticket.assignee_id = technician.id
    # Prise en charge : un ticket encore "open" passe automatiquement "in_progress".
    if ticket.status == TicketStatus.OPEN:
        ticket.status = TicketStatus.IN_PROGRESS
    db.commit()
    db.refresh(ticket)
    return ticket


# POST /tickets/{ticket_id}/status : faire avancer le ticket dans son cycle de vie.
@router.post("/{ticket_id}/status", response_model=TicketRead)
def change_status(
    ticket_id: int, status_in: TicketStatusUpdate, db: SessionDep, current_user: CurrentUser
):
    ticket = get_visible_ticket(db, ticket_id, current_user, lock=True)
    new_status = status_in.status
    # 1) Cet utilisateur a-t-il le droit d'agir sur ce ticket ? Sinon 403.
    if not can_change_status(current_user, ticket, new_status):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous ne pouvez pas modifier le statut de ce ticket",
        )
    # 2) Le passage est-il autorisé par la machine à états ? Sinon 409.
    if not is_transition_allowed(ticket.status, new_status):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            # .value : le texte de l'enum ("resolved") pour un message lisible.
            detail=f"Transition interdite : {ticket.status.value} -> {new_status.value}",
        )
    ticket.status = new_status
    # À la clôture, on note la date (utile pour mesurer les délais de résolution).
    if new_status == TicketStatus.CLOSED:
        ticket.closed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(ticket)
    return ticket


# POST /tickets/{ticket_id}/comments : ajouter un message à la conversation du ticket.
@router.post(
    "/{ticket_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    ticket_id: int, comment_in: CommentCreate, db: SessionDep, current_user: CurrentUser
):
    # Il faut pouvoir voir le ticket pour le commenter (auteur ou équipe support).
    ticket = get_visible_ticket(db, ticket_id, current_user)
    if ticket.status == TicketStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Un ticket fermé ne peut plus être commenté"
        )
    comment = Comment(ticket_id=ticket.id, author_id=current_user.id, content=comment_in.content)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment
