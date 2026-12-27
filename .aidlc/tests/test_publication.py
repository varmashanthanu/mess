"""Publication contracts and approval binding in disposable fixtures."""

import copy

import evidence
import lib
import pr_body
import pytest
from test_gates import fill_plan, plan_data, prompt
from test_gates import repo as repo_fixture
from test_review import evidence_fixture, finding

repo = repo_fixture


def prepare(root, publication, full=False, findings=None):
    _, directory = evidence_fixture(root, full=full, findings=findings)
    plan = plan_data()
    plan["pr"] = publication
    fill_plan(root, plan)
    prompt(root, "APPROVE PLAN sample")
    state = lib.load_state(root)
    for name in ("verify", "review"):
        recorded = lib.read(directory / f"{name}.json")
        recorded.update(evidence.binding(root, state))
        lib.write(directory / f"{name}.json", recorded)
    return state, directory


def publication(audience="end user"):
    return {
        "title": "Add a due-date filter to goals",
        "changes": "Filter the goals list by due date and show an empty state when no goals match.",
        "usage": [
            {
                "audience": audience,
                "prerequisites": ["Sign in with access to goals."],
                "steps": ["Open **Goals**.", "Choose a date in **Due before**."],
                "expected_result": "Only goals due before the selected date appear.",
            }
        ],
        "usage_omission_reason": "",
        "limitations": [
            "Goals without a due date are excluded while the filter is active."
        ],
        "diagram": None,
    }


@pytest.mark.parametrize(
    "audience", ["end user", "administrator", "developer", "operator"]
)
def test_audience_procedures_are_rendered_before_evidence(repo, audience):
    data = publication(audience)
    if audience == "administrator":
        data["title"] = "Add an approval action to testimonials"
        data["usage"][0].update(
            prerequisites=[
                "Sign in to Django admin with testimonial change permission."
            ],
            steps=[
                "Open **Testimonials**.",
                "Select entries and choose **Approve selected testimonials**.",
            ],
            expected_result="The selected testimonials become approved.",
        )
    if audience == "developer":
        data["usage"][0]["example"] = {
            "language": "http",
            "code": "GET /api/v1/goals/?due_before=2026-12-31\nAuthorization: Bearer <token>",
        }
    state, _ = prepare(repo, data)
    title, body = pr_body.generate(repo, state)
    visible = body.split("<details>")[0]
    assert title == data["title"] and not title.startswith("sample:")
    assert "Feature: `sample`" in visible
    entry = data["usage"][0]
    assert visible.index(entry["prerequisites"][0]) < visible.index(
        "1. " + entry["steps"][0]
    )
    assert entry["expected_result"] in visible and data["limitations"][0] in visible
    assert "Full verification has not been recorded" in visible
    assert (
        "## Purpose" in visible
        and "## Changes" in visible
        and "## Validation" in visible
    )
    if audience == "developer":
        assert "```http\nGET /api/v1/goals/" in visible
    assert "diff SHA-256" not in visible and "diff SHA-256" in body


def test_no_usage_omits_section_but_explains_why(repo):
    data = plan_data()["pr"]
    state, _ = prepare(repo, data)
    _, body = pr_body.generate(repo, state)
    assert "## How to use" not in body
    assert (
        "Usage omitted: " + data["usage_omission_reason"] in body.split("<details>")[0]
    )


def test_diagram_has_plain_text_equivalent_and_omits_when_absent(repo):
    data = publication()
    data["diagram"] = {
        "mermaid": "flowchart LR\n  A[Choose date] --> B[Filter goals]\n  B --> C[Show matching goals]",
        "explanation": "Selecting a date filters the goals list and displays matching goals.",
    }
    state, _ = prepare(repo, data)
    _, body = pr_body.generate(repo, state)
    visible = body.split("<details>")[0]
    assert "```mermaid\nflowchart LR" in visible
    assert data["diagram"]["explanation"] in visible
    assert visible.index(data["diagram"]["explanation"]) < visible.index("```mermaid")


@pytest.mark.parametrize(
    "defect",
    [
        "missing-pr",
        "long-title",
        "newline-title",
        "empty-changes",
        "missing-steps",
        "bad-audience",
        "missing-result",
        "missing-omission",
        "conflicting-omission",
        "bad-diagram",
        "no-diagram-explanation",
        "invalid-limitations",
    ],
)
def test_invalid_publication_blocks_plan_approval(repo, defect):
    _, directory = evidence_fixture(repo)
    data = plan_data()
    pr = publication()
    data["pr"] = pr
    if defect == "missing-pr":
        del data["pr"]
    if defect == "long-title":
        pr["title"] = "a" * 73
    if defect == "newline-title":
        pr["title"] = "Add filter\nMore text"
    if defect == "empty-changes":
        pr["changes"] = ""
    if defect == "missing-steps":
        pr["usage"][0]["steps"] = []
    if defect == "bad-audience":
        pr["usage"][0]["audience"] = "anybody"
    if defect == "missing-result":
        del pr["usage"][0]["expected_result"]
    if defect == "missing-omission":
        pr["usage"] = []
    if defect == "conflicting-omission":
        pr["usage_omission_reason"] = "No usage"
    if defect == "bad-diagram":
        pr["diagram"] = {"mermaid": "not a diagram", "explanation": "Flow"}
    if defect == "no-diagram-explanation":
        pr["diagram"] = {"mermaid": "flowchart LR\nA-->B"}
    if defect == "invalid-limitations":
        pr["limitations"] = "None"
    fill_plan(repo, data)
    with pytest.raises(lib.Error):
        prompt(repo, "APPROVE PLAN sample")
    assert "plan" not in lib.load_state(repo)["approvals"]


def test_pr_edit_revokes_approval_and_old_evidence(repo):
    data = publication()
    state, directory = prepare(repo, data)
    pr_body.generate(repo, state)
    amended = plan_data()
    amended["pr"] = copy.deepcopy(data)
    amended["pr"]["usage"][0]["steps"][0] = "Open **All goals**."
    fill_plan(repo, amended)
    with lib.locked(repo):
        state = lib.sync(repo, lib.load_state(repo))
    assert state["phase"] == "PLAN" and "plan" not in state["approvals"]
    with pytest.raises(lib.Error):
        pr_body.generate(repo, state)
    prompt(repo, "APPROVE PLAN sample")
    with pytest.raises(lib.Error, match="verification"):
        pr_body.generate(repo, lib.load_state(repo))


def test_findings_and_known_failures_remain_visible(repo):
    data = publication()
    f = {**finding(), "reviewer": "general"}
    state, directory = prepare(repo, data, full=True, findings=[f])
    result = lib.read(directory / "verify.json")
    result["commands"] = [
        {
            "name": "suite",
            "status": "passed",
            "known_failures": [
                {"name": "case", "reason": "Tracked failure", "expires": "2099-12-31"}
            ],
        },
        {"name": "optional", "status": "skipped"},
    ]
    lib.write(directory / "verify.json", result)
    _, body = pr_body.generate(repo, state)
    visible = body.split("<details>")[0]
    assert f["title"] in visible and f["scenario"] in visible
    assert "Tracked failure" in visible and "Skipped command: optional" in visible
    assert "1 passed, 0 failed, 1 skipped" in visible
    assert "Full verification has not been recorded" not in visible
    assert body.count("<details>") == body.count("</details>")


def test_code_example_fence_does_not_break_with_literal_backticks(repo):
    data = publication("developer")
    data["usage"][0]["example"] = {
        "language": "text",
        "code": "Example containing ``` markers",
    }
    state, _ = prepare(repo, data)
    _, body = pr_body.generate(repo, state)
    assert "````text\nExample containing ``` markers\n````" in body
    assert pr_body.generate(repo, state)[1] == body
