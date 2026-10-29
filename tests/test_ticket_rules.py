# Tests UNITAIRES de la machine à états : pas de base, pas de HTTP.

import pytest

from app.models import TicketStatus
from app.services.ticket_rules import is_transition_allowed

# Raccourcis de noms pour rendre le tableau ci-dessous lisible.
OPEN = TicketStatus.OPEN
IN_PROGRESS = TicketStatus.IN_PROGRESS
RESOLVED = TicketStatus.RESOLVED
CLOSED = TicketStatus.CLOSED


# Un cas par ligne : (statut actuel, statut demandé, autorisé ?).
@pytest.mark.parametrize(
    ("current", "new", "allowed"),
    [
        (OPEN, IN_PROGRESS, True),
        (OPEN, CLOSED, True),
        # On ne peut pas résoudre un ticket que personne n'a pris en charge.
        (OPEN, RESOLVED, False),
        (IN_PROGRESS, RESOLVED, True),
        (IN_PROGRESS, OPEN, True),
        (RESOLVED, CLOSED, True),
        # Le problème est revenu : on reprend le ticket.
        (RESOLVED, IN_PROGRESS, True),
        # Fermé = état final.
        (CLOSED, OPEN, False),
        (CLOSED, IN_PROGRESS, False),
    ],
)
def test_transitions(current: TicketStatus, new: TicketStatus, allowed: bool):
    assert is_transition_allowed(current, new) is allowed
