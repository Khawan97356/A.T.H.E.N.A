"""Filtrage non destructif des souvenirs ATHENA."""


def filter_trusted_memories(memories: list[dict]) -> list[dict]:
    """Sélectionne les déclarations utilisateur pour le contexte factuel."""

    trusted = []

    for memory in memories:
        if (
            memory.get("source") == "user"
            and memory.get("memory_type") == "user_statement"
        ):
            trusted.append(dict(memory))

    return trusted