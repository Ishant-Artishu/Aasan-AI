"""Opt-in full dataset exercise using simulated AWS services."""
import os
import pytest
pytest.importorskip("moto")
from test_cloud import cloud, request, submit, process


@pytest.mark.skipif(os.environ.get("AASAN_SCALE_TEST") != "1", reason="opt-in full RAPID run")
def test_demo_cloud(cloud):
    path = "/events/"+request("POST","/events/demo",code=201)["eventId"]
    ctx = submit(cloud,path,body={"mode":"RAPID"})
    job = process(ctx)
    data = request("GET",path)
    plan = data["activePlan"]
    assert plan["validationStatus"] == "PASSED"
    assert len(plan["assignments"]) == 400
    assert data["latestCertificate"]["planId"] == plan["planId"]
    print("Selected",plan["strategyName"],"evaluations",job["totalSteps"],
          "verified",plan["verifiedCount"],"of",plan["totalScenarios"])
