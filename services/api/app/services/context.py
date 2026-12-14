from app.services.memory import get_memory


def build_user_context() -> str:
    context = []

    user_name = get_memory("user_name")
    project_name = get_memory("project_name")
    preferred_language = get_memory("preferred_language")
    location = get_memory("location")

    if user_name:
        context.append(
            f"Nom utilisateur : {user_name}"
        )

    if project_name:
        context.append(
            f"Projet principal : {project_name}"
        )

    if preferred_language:
        context.append(
            f"Langue : {preferred_language}"
        )

    if location:
        context.append(
            f"Localisation : {location}"
        )

    return "\n".join(context)