"""Additive account migration, also run by startup under its existing schema lock.

No existing table, record, ownership, or anonymous session is altered. Back up the
database before deployment; use an isolated Neon branch for preview verification.
"""
from .models import AccountUser, LoginSession, OAuthFlow, AccountRecord


def migrate_accounts(connection):
    for model in (AccountUser, LoginSession, OAuthFlow, AccountRecord):
        model.__table__.create(connection, checkfirst=True)
