"""Tests d'intégration du gestionnaire de plans."""

import pytest

from app.repositories.plans import (
    create_plan,
    delete_plan,
    get_plan,
    update_step,
)


@pytest.fixture
def test_plan():
    """Créer un plan temporaire et le nettoyer après le test."""

    plan_id = create_plan(
        "Test ATHENA Planner",
        [
            "Première étape",
            "Deuxième étape",
        ],
    )

    try:
        yield plan_id
    finally:
        delete_plan(plan_id)


def test_plan_initially_active(test_plan):
    plan = get_plan(test_plan)

    assert plan is not None
    assert plan["status"] == "active"
    assert len(plan["steps"]) == 2


def test_plan_completed_automatically(test_plan):
    plan = get_plan(test_plan)

    for step in plan["steps"]:
        assert update_step(
            test_plan,
            step["id"],
            True,
        )

    updated = get_plan(test_plan)

    assert updated["status"] == "completed"
    assert all(
        step["completed"]
        for step in updated["steps"]
    )


def test_plan_reactivated(test_plan):
    plan = get_plan(test_plan)

    for step in plan["steps"]:
        update_step(test_plan, step["id"], True)

    assert get_plan(test_plan)["status"] == "completed"

    first_step_id = plan["steps"][0]["id"]

    assert update_step(
        test_plan,
        first_step_id,
        False,
    )

    updated = get_plan(test_plan)

    assert updated["status"] == "active"


def test_invalid_step(test_plan):
    assert update_step(
        test_plan,
        -1,
        True,
    ) is False