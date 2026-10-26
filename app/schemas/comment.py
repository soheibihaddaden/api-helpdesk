from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# Corps de POST /tickets/{id}/comments.
class CommentCreate(BaseModel):
    # Entre 1 et 5000 caractères.
    content: str = Field(min_length=1, max_length=5000)


# Un commentaire renvoyé au client.
class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    author_id: int
    content: str
    created_at: datetime
