# Tests des tickets : création, visibilité, filtres, pagination, assignation, statuts, commentaires.

from fastapi.testclient import TestClient

from app.models import TicketPriority, User
from tests.conftest import auth


def test_create_ticket(client: TestClient, alice: User):
    response = client.post(
        "/tickets",
        json={"title": "VPN en panne", "description": "Impossible de me connecter au VPN."},
        headers=auth(alice),
    )
    assert response.status_code == 201
    data = response.json()
    # Valeurs par défaut : ouvert, priorité moyenne, personne d'assigné.
    assert data["status"] == "open"
    assert data["priority"] == "medium"
    assert data["assignee_id"] is None
    assert data["creator_id"] == alice.id


def test_user_sees_only_own_tickets(
    client: TestClient, alice: User, bob: User, tech: User, make_ticket
):
    make_ticket(alice, "Ticket d'Alice")
    make_ticket(bob, "Ticket de Bob")
    # Alice ne voit que le sien...
    alice_page = client.get("/tickets", headers=auth(alice)).json()
    assert [t["title"] for t in alice_page["items"]] == ["Ticket d'Alice"]
    assert alice_page["total"] == 1
    # ...le technicien voit les deux.
    assert client.get("/tickets", headers=auth(tech)).json()["total"] == 2


def test_other_user_gets_404_on_detail(client: TestClient, alice: User, bob: User, make_ticket):
    ticket = make_ticket(alice)
    # 404 et non 403 : Bob ne doit même pas savoir que ce ticket existe.
    assert client.get(f"/tickets/{ticket.id}", headers=auth(bob)).status_code == 404


def test_pagination_returns_total(client: TestClient, alice: User, make_ticket):
    # range(5) produit 0, 1, 2, 3, 4 : on crée 5 tickets.
    for i in range(5):
        make_ticket(alice, f"Ticket {i}")
    page = client.get("/tickets", params={"skip": 2, "limit": 2}, headers=auth(alice)).json()
    # 2 éléments sur cette page, mais 5 au total.
    assert len(page["items"]) == 2
    assert page["total"] == 5
    assert (page["skip"], page["limit"]) == (2, 2)


def test_tickets_sorted_by_priority(client: TestClient, alice: User, make_ticket):
    make_ticket(alice, "Faible", TicketPriority.LOW)
    make_ticket(alice, "Urgent", TicketPriority.URGENT)
    make_ticket(alice, "Moyen", TicketPriority.MEDIUM)
    items = client.get("/tickets", headers=auth(alice)).json()["items"]
    # Ordre de déclaration de l'ENUM PostgreSQL, du plus haut au plus bas.
    assert [t["title"] for t in items] == ["Urgent", "Moyen", "Faible"]


def test_filters_by_status_priority_and_technician(
    client: TestClient, alice: User, admin: User, tech: User, make_ticket
):
    urgent = make_ticket(alice, "Serveur down", TicketPriority.URGENT)
    make_ticket(alice, "Souris", TicketPriority.LOW)
    # L'admin assigne le ticket urgent au technicien (il passe alors "in_progress").
    client.post(f"/tickets/{urgent.id}/assign", json={"technician_id": tech.id}, headers=auth(admin))

    # Fonction locale : les titres renvoyés pour ces paramètres d'URL.
    def titles(**params) -> list[str]:
        page = client.get("/tickets", params=params, headers=auth(admin)).json()
        return [t["title"] for t in page["items"]]

    assert titles(priority="urgent") == ["Serveur down"]
    assert titles(status="open") == ["Souris"]
    assert titles(assignee_id=tech.id) == ["Serveur down"]
    # Plusieurs filtres à la fois : conditions combinées avec AND.
    assert titles(status="in_progress", priority="low") == []


def test_admin_assigns_ticket(client: TestClient, alice: User, admin: User, tech: User, make_ticket):
    ticket = make_ticket(alice)
    response = client.post(
        f"/tickets/{ticket.id}/assign", json={"technician_id": tech.id}, headers=auth(admin)
    )
    assert response.status_code == 200
    assert response.json()["assignee_id"] == tech.id
    # Prise en charge automatique.
    assert response.json()["status"] == "in_progress"


def test_technician_can_only_assign_himself(
    client: TestClient, alice: User, tech: User, tech2: User, make_ticket
):
    ticket = make_ticket(alice)
    # Assigner un collègue : interdit.
    other = client.post(
        f"/tickets/{ticket.id}/assign", json={"technician_id": tech2.id}, headers=auth(tech)
    )
    assert other.status_code == 403
    # Se l'assigner à soi-même : autorisé.
    me = client.post(
        f"/tickets/{ticket.id}/assign", json={"technician_id": tech.id}, headers=auth(tech)
    )
    assert me.status_code == 200


def test_assign_to_non_technician_returns_400(
    client: TestClient, alice: User, bob: User, admin: User, make_ticket
):
    ticket = make_ticket(alice)
    response = client.post(
        f"/tickets/{ticket.id}/assign", json={"technician_id": bob.id}, headers=auth(admin)
    )
    assert response.status_code == 400


def test_simple_user_cannot_assign(client: TestClient, alice: User, tech: User, make_ticket):
    ticket = make_ticket(alice)
    response = client.post(
        f"/tickets/{ticket.id}/assign", json={"technician_id": tech.id}, headers=auth(alice)
    )
    assert response.status_code == 403


def test_full_lifecycle(client: TestClient, alice: User, admin: User, tech: User, make_ticket):
    ticket = make_ticket(alice)
    client.post(f"/tickets/{ticket.id}/assign", json={"technician_id": tech.id}, headers=auth(admin))
    # Le technicien assigné résout le ticket.
    resolved = client.post(
        f"/tickets/{ticket.id}/status", json={"status": "resolved"}, headers=auth(tech)
    )
    assert resolved.json()["status"] == "resolved"
    # L'auteur confirme en fermant le ticket : la date de clôture est remplie.
    closed = client.post(
        f"/tickets/{ticket.id}/status", json={"status": "closed"}, headers=auth(alice)
    )
    assert closed.json()["status"] == "closed"
    assert closed.json()["closed_at"] is not None


def test_forbidden_transition_returns_409(
    client: TestClient, alice: User, admin: User, make_ticket
):
    ticket = make_ticket(alice)
    # open -> resolved n'existe pas dans la machine à états.
    response = client.post(
        f"/tickets/{ticket.id}/status", json={"status": "resolved"}, headers=auth(admin)
    )
    assert response.status_code == 409
    assert "Transition interdite" in response.json()["detail"]


def test_unassigned_technician_cannot_change_status(
    client: TestClient, alice: User, admin: User, tech: User, tech2: User, make_ticket
):
    ticket = make_ticket(alice)
    client.post(f"/tickets/{ticket.id}/assign", json={"technician_id": tech.id}, headers=auth(admin))
    # tech2 n'est pas assigné à ce ticket.
    response = client.post(
        f"/tickets/{ticket.id}/status", json={"status": "resolved"}, headers=auth(tech2)
    )
    assert response.status_code == 403


def test_creator_can_only_close(client: TestClient, alice: User, make_ticket):
    ticket = make_ticket(alice)
    # L'auteur ne peut pas se mettre lui-même "en cours"...
    assert client.post(
        f"/tickets/{ticket.id}/status", json={"status": "in_progress"}, headers=auth(alice)
    ).status_code == 403
    # ...mais il peut fermer son ticket (ex. le problème a disparu tout seul).
    assert client.post(
        f"/tickets/{ticket.id}/status", json={"status": "closed"}, headers=auth(alice)
    ).status_code == 200


def test_comments_conversation(client: TestClient, alice: User, tech: User, make_ticket):
    ticket = make_ticket(alice)
    client.post(f"/tickets/{ticket.id}/comments", json={"content": "Avez-vous redémarré ?"}, headers=auth(tech))
    response = client.post(
        f"/tickets/{ticket.id}/comments", json={"content": "Oui, deux fois."}, headers=auth(alice)
    )
    assert response.status_code == 201
    # Le détail du ticket contient la conversation, dans l'ordre chronologique.
    detail = client.get(f"/tickets/{ticket.id}", headers=auth(alice)).json()
    assert [c["content"] for c in detail["comments"]] == ["Avez-vous redémarré ?", "Oui, deux fois."]


def test_cannot_comment_closed_ticket(client: TestClient, alice: User, make_ticket):
    ticket = make_ticket(alice)
    client.post(f"/tickets/{ticket.id}/status", json={"status": "closed"}, headers=auth(alice))
    response = client.post(
        f"/tickets/{ticket.id}/comments", json={"content": "Encore une question"}, headers=auth(alice)
    )
    assert response.status_code == 409


def test_other_user_cannot_comment(client: TestClient, alice: User, bob: User, make_ticket):
    ticket = make_ticket(alice)
    response = client.post(
        f"/tickets/{ticket.id}/comments", json={"content": "Je m'incruste"}, headers=auth(bob)
    )
    assert response.status_code == 404
