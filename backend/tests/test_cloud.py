"""Offline contract tests. No live resources, tokens or passwords."""
import json
from pathlib import Path
import pytest

pytest.importorskip("moto")
import boto3
from moto import mock_aws
from backend.src.cloud.handlers import api_handler, worker_handler
from backend.src.cloud.storage import CloudRepository
from backend.src.repositories import ConflictError

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def cloud(monkeypatch):
    for k in ("AWS_PROFILE", "AWS_DEFAULT_PROFILE", "AWS_SESSION_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    for k,v in dict(AWS_ACCESS_KEY_ID="testing", AWS_SECRET_ACCESS_KEY="testing",
                    AWS_DEFAULT_REGION="ap-southeast-2", DATA_TABLE="Data", ARTIFACT_BUCKET="test-artifacts").items():
        monkeypatch.setenv(k, v)
    with mock_aws():
        boto3.client("s3").create_bucket(Bucket="test-artifacts",
                CreateBucketConfiguration={"LocationConstraint":"ap-southeast-2"})
        boto3.client("dynamodb").create_table(TableName="Data",BillingMode="PAY_PER_REQUEST",
            KeySchema=[dict(AttributeName="PK",KeyType="HASH"),dict(AttributeName="SK",KeyType="RANGE")],
            AttributeDefinitions=[dict(AttributeName=k,AttributeType="S") for k in ("PK","SK")])
        sfn = boto3.client("stepfunctions")
        arn = sfn.create_state_machine(name="Rapid", roleArn="arn:aws:iam::123456789012:role/test",
          definition=(ROOT/"infrastructure/rapid.asl.json").read_text())["stateMachineArn"]
        monkeypatch.setenv("WORKFLOW_ARN",arn)
        yield sfn, arn


def request(method,path,body=None,owner="alice",code=200):
    event = {"version":"2.0","rawPath":path,"rawQueryString":"","headers":{"content-type":"application/json"},
             "requestContext":{"http":{"method":method,"path":path,"sourceIp":"127.0.0.1"},
                               "authorizer":{"jwt":{"claims":{"sub":owner,"token_use":"access"}}}},
             "body":json.dumps(body) if body is not None else None,"isBase64Encoded":False}
    resp = api_handler(event,None)
    assert resp["statusCode"] == code, str(resp)[:300]
    return json.loads(resp["body"])


def test_access_and_demo(cloud):
    assert api_handler({}, None)["statusCode"] == 401
    event = request("POST","/events/demo",code=201)
    path = "/events/" + event["eventId"]
    assert len(request("GET",path+"/guests")) == 400
    assert request("GET","/events",owner="bob") == []
    request("GET",path,owner="bob",code=404)
    assert request("GET","/events")[0]["ownerId"] == "alice"


def test_pointer_conflict(cloud):
    eid = request("POST","/events",{"eventName":"before"},code=201)["eventId"]
    a, b = CloudRepository("alice"), CloudRepository("alice")
    for r,name in ((a,"first"),(b,"second")):
        event = r.get_event(eid)
        event.eventName = name
        r.update_event(event)
    a.flush()
    with pytest.raises(ConflictError):
        b.flush()
    assert CloudRepository("alice").get_event(eid).eventName == "first"


def submit(cloud, path, action="/plans/generate", body=None):
    job = request("POST",path+action,body or {"strategies":["A_COMFORT_FIRST","F_COMBINED_RESERVE"]},code=202)
    sfn, arn = cloud
    runs = sfn.list_executions(stateMachineArn=arn)["executions"]
    run = next(x for x in runs if x["name"] == job["jobId"])
    return json.loads(sfn.describe_execution(executionArn=run["executionArn"])["input"])


def process(ctx):
    batch = worker_handler(dict(ctx,op="prepare"),None)
    results = [worker_handler(dict(op="evaluate",owner=ctx["owner"],data=batch["data"],pair=p),None)
               for p in batch["tasks"]]
    worker_handler(dict(ctx,op="finish",batch=batch,results=results),None)
    job = request("GET","/jobs/"+ctx["job"])
    assert job["state"] == "COMPLETED"
    return job


def small_event():
    path = "/events/"+request("POST","/events",{"eventName":"Practice"},code=201)["eventId"]
    request("PUT",path+"/venue",json.loads((ROOT/"datasets/debug_venue_3tables.json").read_text()))
    request("POST",path+"/guests/import",{"csvText":(ROOT/"datasets/debug_20_guests.csv").read_text()})
    return path


def test_cloud_rapid_and_resimulation(cloud):
    path = small_event()
    ctx = submit(cloud, path)
    request("GET","/jobs/"+ctx["job"],owner="bob",code=404)
    job = process(ctx)
    data = request("GET",path)
    assert data["activePlan"]["planId"] == job["resultId"]
    assert data["latestCertificate"]["planVersion"] == data["activePlan"]["version"]
    assert data["comparison"]["aasan"]["totalScenarios"] > 0
    result = process(submit(cloud,path,"/simulations",{"compareConventional":True}))
    assert result["resultId"] == request("GET",path)["latestCertificate"]["certificateId"]
    scenario = dict(scenarioId="live",type="UNEXPECTED_FAMILY",name="Late",params={"guestCount":2})
    preview = request("POST",path+"/recovery/preview",scenario)
    assert preview["validationPassed"]
    mutation = dict(scenario=scenario,expectedVersion=preview["eventVersion"])
    request("POST",path+"/recovery/commit",mutation)
    request("POST",path+"/recovery/commit",mutation,code=409)
    assert len(request("GET",path+"/guests")) == 22


def test_stale_snapshot(cloud):
    path = small_event()
    ctx = submit(cloud,path)
    request("PATCH",path,{"eventName":"Edited"})
    with pytest.raises(RuntimeError):
        worker_handler(dict(ctx,op="prepare"),None)
    assert request("GET","/jobs/"+ctx["job"])["state"] == "FAILED"
    assert request("GET",path)["activePlan"] is None
