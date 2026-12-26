import pytest
from eval.constraints import CASES
from backend.agent.scheduling import validate, instant


@pytest.mark.parametrize("candidate,events,deadline,expected", CASES)
def test_constraints(candidate, events, deadline, expected):
    assert validate(candidate, events, deadline) == expected


@pytest.mark.parametrize("wall", ["2027-03-14T02:30", "2027-11-07T01:30"])
def test_dst_requires_offset(wall):
    with pytest.raises(ValueError):
        instant(wall)
