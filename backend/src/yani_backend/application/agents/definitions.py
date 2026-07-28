"""Built-in specialist definitions; model providers remain configurable."""

from uuid import NAMESPACE_URL, uuid5

from yani_backend.application.agents.schemas import (
    AgentCapability,
    AgentDefinitionRecord,
    AgentRole,
)


def _definition(
    role: AgentRole,
    name: str,
    description: str,
    capabilities: tuple[AgentCapability, ...],
    reviews: tuple[AgentCapability, ...] = (),
) -> AgentDefinitionRecord:
    return AgentDefinitionRecord(
        id=uuid5(NAMESPACE_URL, f"yani-agent:{role.value}"),
        name=name,
        role=role,
        description=description,
        capabilities=capabilities,
        supported_task_types=tuple(item.value for item in capabilities),
        model_configuration_id=None,
        model_name="mock-agent-v1",
        enabled=True,
        system_prompt_version="1",
        maximum_context_tokens=12000,
        default_timeout_seconds=300,
        review_responsibilities=reviews,
    )


def builtin_agent_definitions() -> tuple[AgentDefinitionRecord, ...]:
    return (
        _definition(
            AgentRole.LEAD_ORCHESTRATOR,
            "Lead Orchestrator",
            "Plans bounded engineering work.",
            (AgentCapability.PROJECT_PLANNING, AgentCapability.CODE_REVIEW),
        ),
        _definition(
            AgentRole.SOFTWARE_ARCHITECT,
            "Software Architect",
            "Designs maintainable system boundaries.",
            (AgentCapability.ARCHITECTURE_DESIGN, AgentCapability.PROJECT_PLANNING),
            (
                AgentCapability.BACKEND_DEVELOPMENT,
                AgentCapability.DATABASE_DESIGN,
                AgentCapability.SECURITY_REVIEW,
            ),
        ),
        _definition(
            AgentRole.BACKEND_ENGINEER,
            "Backend Engineer",
            "Implements service and API changes.",
            (AgentCapability.BACKEND_DEVELOPMENT, AgentCapability.CODE_REVIEW),
            (AgentCapability.TESTING, AgentCapability.SECURITY_REVIEW),
        ),
        _definition(
            AgentRole.FRONTEND_ENGINEER,
            "Frontend Engineer",
            "Implements accessible web interfaces.",
            (AgentCapability.FRONTEND_DEVELOPMENT, AgentCapability.CODE_REVIEW),
            (AgentCapability.TESTING,),
        ),
        _definition(
            AgentRole.DATABASE_SPECIALIST,
            "Database Specialist",
            "Designs schemas and migrations.",
            (AgentCapability.DATABASE_DESIGN, AgentCapability.CODE_REVIEW),
            (AgentCapability.BACKEND_DEVELOPMENT, AgentCapability.DEVOPS),
        ),
        _definition(
            AgentRole.TEST_ENGINEER,
            "Test Engineer",
            "Designs verification strategies and tests.",
            (AgentCapability.TESTING, AgentCapability.CODE_REVIEW),
        ),
        _definition(
            AgentRole.DEVOPS_SPECIALIST,
            "DevOps Specialist",
            "Plans reproducible builds and operations.",
            (AgentCapability.DEVOPS, AgentCapability.CODE_REVIEW),
            (AgentCapability.SECURITY_REVIEW,),
        ),
        _definition(
            AgentRole.NETWORKING_SPECIALIST,
            "Networking Specialist",
            "Reviews network and service boundaries.",
            (AgentCapability.NETWORKING, AgentCapability.CODE_REVIEW),
            (AgentCapability.SECURITY_REVIEW,),
        ),
        _definition(
            AgentRole.AI_ENGINEER,
            "AI and ML Engineer",
            "Designs model and retrieval integrations.",
            (AgentCapability.MACHINE_LEARNING, AgentCapability.CODE_REVIEW),
            (AgentCapability.SECURITY_REVIEW, AgentCapability.TESTING),
        ),
        _definition(
            AgentRole.SECURITY_REVIEWER,
            "Security Reviewer",
            "Identifies defensive security and privacy risks.",
            (AgentCapability.SECURITY_REVIEW, AgentCapability.CODE_REVIEW),
        ),
        _definition(
            AgentRole.DOCUMENTATION_SPECIALIST,
            "Documentation Specialist",
            "Documents decisions and usage.",
            (AgentCapability.DOCUMENTATION, AgentCapability.CODE_REVIEW),
        ),
    )
