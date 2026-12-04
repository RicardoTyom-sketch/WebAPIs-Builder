from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Slug = Annotated[str, StringConstraints(max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]
BuildID = Annotated[str, StringConstraints(pattern=r"^build-[0-9a-f]{8}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Cover(Input):
    data: str = Field(min_length=16, max_length=6_000_000, description="Imagen WebP en base64.")
    alt: str = Field(min_length=1, max_length=180)


class Post(Input):
    post_id: int = Field(ge=1)
    title: str = Field(min_length=5, max_length=150)
    slug: Slug
    content: str = Field(min_length=1, max_length=200_000)
    cover: Cover | None = None


class Section(Input):
    title: str = Field(min_length=1, max_length=150)
    content: str = Field(min_length=1, max_length=20_000)
    order: int = Field(ge=1)


class Landing(Input):
    headline: str = Field(min_length=5, max_length=120)
    summary: str | None = Field(default=None, max_length=300)
    sections: list[Section] = Field(max_length=30)

    @model_validator(mode="after")
    def unique_orders(self):
        if len({section.order for section in self.sections}) != len(self.sections):
            raise ValueError("La landing tiene secciones con órdenes duplicados.")
        return self


class Snapshot(Input):
    blog_id: int = Field(ge=1, le=2_147_483_647)
    blog_name: str = Field(default="Bitácora profesional", min_length=3, max_length=100)
    blog_description: str | None = Field(default=None, max_length=300)
    portrait: Cover | None = None
    landing: Landing | None = None
    posts: list[Post]

    @model_validator(mode="after")
    def consistent_content(self):
        if not self.landing and not self.posts:
            raise ValueError("Se requiere una landing o al menos una entrada.")
        if len({post.slug for post in self.posts}) != len(self.posts):
            raise ValueError("Dos entradas tienen el mismo slug.")
        if len({post.post_id for post in self.posts}) != len(self.posts):
            raise ValueError("Dos entradas tienen el mismo identificador.")
        return self


class Build(BaseModel):
    build_id: BuildID
    blog_id: int
    built_at: datetime
    pages_count: int
    preview_url: str
