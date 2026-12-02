"""Declarative base shared by every ORM model."""

from datetime import datetime
from typing import ClassVar

from sqlalchemy import DateTime, Text
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Maps ``str`` to text and ``datetime`` to timestamptz, as in sql/schema_draft.sql."""

    type_annotation_map: ClassVar = {str: Text, datetime: DateTime(timezone=True)}
