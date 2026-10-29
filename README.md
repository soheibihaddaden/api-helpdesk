# API de tickets support (helpdesk)

API REST de support informatique : création de tickets, assignation à un technicien, changement de statut, commentaires, filtres et pagination. Elle est construite avec **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0**, une authentification **JWT**, **Docker** et des tests **PyTest**.

C'est un projet d'apprentissage : **chaque ligne de code est commentée en français**. C'est le troisième d'une série, après [l'API de gestion de stock](https://github.com/soheibihaddaden/api-gestion-stock) et [l'API de demandes de congés](https://github.com/soheibihaddaden/api-gestion-conges). Les nouvelles notions sont listées dans [Nouveaux concepts](#nouveaux-concepts-par-rapport-aux-projets-précédents).

## Fonctionnalités

- **3 rôles** : utilisateur (ouvre des tickets), technicien (les traite), administrateur (supervise et répartit)
- **Inscription libre** (rôle « utilisateur »). L'admin peut nommer des techniciens.
- **Tickets** avec titre, description, priorité (`low`, `medium`, `high`, `urgent`) et statut
- **Assignation** : l'admin assigne à n'importe quel technicien. Un technicien peut seulement se l'assigner à lui-même. Un ticket ouvert passe alors automatiquement « en cours ».
- **Cycle de vie** contrôlé par une machine à états : seuls les passages prévus sont acceptés
- **Commentaires** : une conversation par ticket, renvoyée avec le détail du ticket
- **Liste filtrable** par statut, priorité et technicien, **paginée avec le total**, triée par priorité (urgent d'abord)
- **Confidentialité** : un utilisateur ne voit que ses tickets. Ceux des autres lui répondent 404.

### Cycle de vie d'un ticket

Chemin normal : `open` → `in_progress` → `resolved` → `closed`, avec quelques retours en arrière possibles :

| Statut actuel | Statuts possibles ensuite |
|---|---|
| `open` | `in_progress`, `closed` |
| `in_progress` | `resolved`, `open` |
| `resolved` | `closed`, `in_progress` |
| `closed` | aucun (état final) |

Qui peut changer le statut :
- l'**admin** : tout
- le **technicien assigné** au ticket
- l'**auteur** : seulement fermer son ticket

## Architecture

```
.
├── app/
│   ├── main.py                  # Point d'entrée : app FastAPI + routeurs
│   ├── core/                    # Configuration (.env), Argon2 + JWT
│   ├── db/                      # Base, engine/session, init_db (tables + 1er admin)
│   ├── models/
│   │   ├── user.py              # User + enum Role
│   │   ├── ticket.py            # Ticket + enums TicketStatus et TicketPriority
│   │   └── comment.py           # Comment (lié à un ticket et à un auteur)
│   ├── schemas/                 # Pydantic : TicketDetail imbriqué, TicketPage paginé
│   ├── services/
│   │   └── ticket_rules.py      # Machine à états + droits de chaque rôle
│   └── api/
│       ├── deps.py              # Utilisateur connecté, require_roles, StaffUser
│       └── routes/              # auth.py, users.py, tickets.py
├── tests/                       # PyTest sur PostgreSQL
├── Dockerfile
└── docker-compose.yml           # API (port 8002) + PostgreSQL (port 5435)
```

## Nouveaux concepts par rapport aux projets précédents

| Concept | Où le voir |
|---|---|
| **Machine à états** : un dictionnaire `{statut: ensemble des statuts suivants}` | `app/services/ticket_rules.py` |
| **Ordre d'un ENUM PostgreSQL** : trier par priorité « métier » et non alphabétique | `app/models/ticket.py`, `list_tickets` |
| **`relationship(order_by=...)`** : une relation toujours chargée dans l'ordre | `Ticket.comments` |
| **Pagination avec total** : `COUNT(*)` sur une **sous-requête** (`query.subquery()`) | `list_tickets` |
| **Plusieurs filtres facultatifs** combinés | `list_tickets` |
| **Schéma imbriqué** (un ticket et sa liste de commentaires) | `TicketDetail` dans `app/schemas/ticket.py` |
| **Schéma d'enveloppe** pour une réponse paginée (`items`, `total`, `skip`, `limit`) | `TicketPage` |
| **`selectinload`** et le **problème N+1** | `get_visible_ticket` dans `tickets.py` |
| **404 plutôt que 403** pour ne pas révéler l'existence d'une ressource | `get_visible_ticket` |
| **Effet de bord métier** : l'assignation fait passer le ticket « en cours » | `assign_ticket` |
| **Droits différents selon le rôle sur une même action** (assigner : admin vs technicien) | `assign_ticket` |
| **Paramètres « keyword-only »** (`*` dans la signature) | `get_visible_ticket`, `tests/conftest.py` |

## Démarrer avec Docker

```bash
cp .env.example .env          # configuration (change SECRET_KEY en vrai projet)
docker compose up --build     # API + PostgreSQL
```

- API : http://localhost:8002
- Swagger : http://localhost:8002/docs
- Administrateur créé au démarrage : `admin@example.com` / `admin12345`

Les ports sont différents des deux autres projets : les trois peuvent tourner en même temps.

## Développement local

```bash
python3 -m venv .venv && source .venv/bin/activate   # fish : source .venv/bin/activate.fish
pip install -r requirements-dev.txt
cp .env.example .env
docker compose up -d db                               # seulement PostgreSQL
uvicorn app.main:app --reload --port 8002
```

## Tests

```bash
docker compose up -d db   # PostgreSQL doit tourner
pytest                    # 33 tests
```

Il y a des tests unitaires de la machine à états (`test_ticket_rules.py`, avec `parametrize`) et des tests d'intégration HTTP + PostgreSQL. Ils tournent sur une base séparée `helpdesk_db_test`, créée automatiquement.

## Endpoints

| Méthode | Chemin | Accès | Description |
|---|---|---|---|
| POST | `/auth/register` | public | Créer un compte (rôle « user ») |
| POST | `/auth/login` | public | Obtenir un JWT (`username` = e-mail) |
| GET | `/auth/me` | connecté | Mon profil |
| GET | `/users` | technicien, admin | Lister les comptes (`role`, `skip`, `limit`) |
| PATCH | `/users/{id}` | admin | Changer le rôle ou désactiver un compte |
| POST | `/tickets` | connecté | Ouvrir un ticket |
| GET | `/tickets` | connecté | Liste paginée (`status`, `priority`, `assignee_id`, `skip`, `limit`) |
| GET | `/tickets/{id}` | auteur, technicien, admin | Détail avec les commentaires |
| POST | `/tickets/{id}/assign` | technicien (lui-même), admin | Assigner à un technicien |
| POST | `/tickets/{id}/status` | voir le cycle de vie | Changer le statut |
| POST | `/tickets/{id}/comments` | auteur, technicien, admin | Ajouter un commentaire |
| GET | `/health` | public | Vérifier que l'API répond |

## Scénario à essayer dans Swagger

1. `POST /auth/register` : crée `alice@example.com`, puis `theo@example.com`
2. **Authorize** avec `admin@example.com` / `admin12345`, puis `PATCH /users/{id}` sur Théo avec `{"role": "technician"}`
3. **Authorize** avec Alice : `POST /tickets` avec `{"title": "Imprimante en panne", "description": "...", "priority": "high"}`
4. **Authorize** avec Théo : `POST /tickets/{id}/assign` avec son propre id, puis un commentaire, puis `POST /tickets/{id}/status` avec `{"status": "resolved"}`
5. **Authorize** avec Alice : `GET /tickets/{id}` pour voir la conversation, puis ferme le ticket avec `{"status": "closed"}`

## Pour aller plus loin

- **Notes internes** : commentaires visibles seulement par l'équipe support
- **Historique des changements de statut** (table d'audit : qui, quand, de quoi vers quoi)
- **Délais de résolution (SLA)** selon la priorité, et statistiques (`GROUP BY`)
- **Pièces jointes** (`UploadFile`)
- **Recherche plein texte** PostgreSQL sur le titre et la description
- **Migrations Alembic**
