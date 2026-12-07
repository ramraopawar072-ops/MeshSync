import pytest
from app.dashboard.server import Lab

def test_presentation_stages(tmp_path):
    lab=Lab(tmp_path)
    initial=lab.action({"action":"presentation_start"})
    assert initial["presentation"]["stage"]==1
    assert initial["total"]==40
    assert initial["metrics"]["all_replicas_converged"]
    split=lab.action({"action":"presentation_next"})
    assert split["presentation"]["stage"]==2
    assert split["components"]==2 and split["metrics"]["nodes_online"]==9
    assert split["total"]==85
    assert split["metrics"]["coverage_percent"]<100
    with pytest.raises(ValueError):
        lab.action({"action":"advance"})
    restored=lab.action({"action":"presentation_next"})
    assert restored["presentation"]["stage"]==3
    assert restored["components"]==1 and restored["metrics"]["nodes_online"]==10
    assert restored["total"]==85
    final=lab.action({"action":"presentation_next"})
    assert final["presentation"]["stage"]==4
    assert final["metrics"]["all_replicas_converged"]
    assert final["total"]==85
    assert len(final["presentation"]["snapshots"])==4
    assert lab.action({"action":"presentation_exit"})["presentation"] is None
