"""Incident lifecycle helpers."""

from yani_backend.application.operations.manager import OperationsManager
from yani_backend.application.operations.schemas import IncidentResponse


def open_incident(manager: OperationsManager, incident: IncidentResponse) -> IncidentResponse:
    return manager.open_incident(incident)
