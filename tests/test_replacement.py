import pytest
from conftest import plan_for, receipt_for

from vault_retrieval.common import VaultError
from vault_retrieval.coordinator import Coordinator


def test_replacement_preserves_history_requires_new_approval(env):
    service, key, _ = env
    service.refresh()
    c = Coordinator(service)
    plan = plan_for(service)
    old = c.propose(plan)["id"]
    signed = receipt_for(service, key, old)
    original = service.db.execute("SELECT body FROM proposals WHERE id=?", (old,)).fetchone()[0]
    plan["replaces"] = [old]
    new = c.propose(plan)["id"]
    assert old != new
    assert c.propose(plan)["id"] == new
    row = service.db.execute("SELECT body,state FROM proposals WHERE id=?", (old,)).fetchone()
    assert row["body"] == original and row["state"] == "superseded"
    assert service.db.execute("SELECT proposal_id FROM work").fetchone()[0] == new
    assert not (service.config.vault / plan["changes"][0]["path"]).exists()
    with pytest.raises(VaultError):
        c.apply(old, signed)
    with pytest.raises(VaultError):
        c.apply(new, signed)
    assert c.apply(new, receipt_for(service, key, new))["state"] == "completed"


@pytest.mark.parametrize("failure", ["unknown", "approved", "omitted", "invalid_content"])
def test_failed_replacement_keeps_reservation(env, failure):
    service, _, _ = env
    service.refresh()
    c = Coordinator(service)
    plan = plan_for(service)
    old = c.propose(plan)["id"]
    plan["replaces"] = [old]
    if failure == "unknown":
        plan["replaces"] = ["0" * 64]
    elif failure == "approved":
        with service.db:
            service.db.execute("UPDATE proposals SET state='approved' WHERE id=?", (old,))
    elif failure == "omitted":
        plan["sources"] = []
    else:
        plan["changes"][0]["content"] += "\n[[missing note]]\n"
    with pytest.raises(VaultError):
        c.propose(plan)
    assert service.db.execute("SELECT state FROM proposals WHERE id=?", (old,)).fetchone()[0] == (
        "approved" if failure == "approved" else "pending"
    )
    assert service.db.execute("SELECT proposal_id FROM work").fetchone()[0] == old
