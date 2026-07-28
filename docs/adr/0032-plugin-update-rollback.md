# ADR 0032: Treat updates as reversible lifecycle changes

Updates require compatibility and fresh permission review. Previous package
metadata and capability registrations remain available for rollback; revoked
permissions are not silently restored.
