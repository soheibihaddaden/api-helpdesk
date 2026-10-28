# Règles métier des tickets : cycle de vie (machine à états) et droits de chaque rôle.
# Ce sont des fonctions pures (ni base, ni HTTP) : faciles à lire et à tester (tests/test_ticket_rules.py).

from app.models import Role, Ticket, TicketStatus, User

# MACHINE À ÉTATS : pour chaque statut (clé du dictionnaire), l'ensemble des statuts vers
# lesquels on a le droit de passer. Tout passage absent de ce tableau est interdit.
# Chemin normal : open -> in_progress -> resolved -> closed (avec des retours en arrière possibles).
# dict[clé, valeur] : un dictionnaire ; set[...] : un ensemble (sans doublons, recherche rapide avec "in").
ALLOWED_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    # Un ticket ouvert peut être pris en charge, ou fermé directement (doublon, erreur...).
    TicketStatus.OPEN: {TicketStatus.IN_PROGRESS, TicketStatus.CLOSED},
    # En cours : résolu, ou remis dans la file d'attente.
    TicketStatus.IN_PROGRESS: {TicketStatus.RESOLVED, TicketStatus.OPEN},
    # Résolu : fermé (c'est confirmé) ou repris (le problème est revenu).
    TicketStatus.RESOLVED: {TicketStatus.CLOSED, TicketStatus.IN_PROGRESS},
    # Fermé : état final, plus aucune transition possible. set() = ensemble vide.
    TicketStatus.CLOSED: set(),
}

# Les rôles de l'équipe support.
STAFF_ROLES = {Role.TECHNICIAN, Role.ADMIN}


# L'utilisateur fait-il partie de l'équipe support ?
def is_staff(user: User) -> bool:
    return user.role in STAFF_ROLES


# Peut-il voir ce ticket ? L'équipe support voit tout ; un utilisateur, seulement les siens.
def can_view(user: User, ticket: Ticket) -> bool:
    return is_staff(user) or ticket.creator_id == user.id


# Le passage du statut "current" au statut "new" est-il prévu par la machine à états ?
def is_transition_allowed(current: TicketStatus, new: TicketStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]


# Cet utilisateur a-t-il le droit de mettre ce ticket dans le statut "new_status" ?
def can_change_status(user: User, ticket: Ticket, new_status: TicketStatus) -> bool:
    # L'admin peut tout faire.
    if user.role == Role.ADMIN:
        return True
    # Un technicien ne fait avancer que les tickets qui lui sont ASSIGNÉS.
    if user.role == Role.TECHNICIAN:
        return ticket.assignee_id == user.id
    # Un simple utilisateur peut seulement fermer son propre ticket.
    return ticket.creator_id == user.id and new_status == TicketStatus.CLOSED
