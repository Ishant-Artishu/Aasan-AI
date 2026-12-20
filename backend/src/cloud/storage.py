"""Single-request unit of work. Store immutable bundles in S3 and CAS the head in DynamoDB."""
import gzip
import json
import os
import threading
import uuid
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key

from ..domain import Event, JobStatus
from ..repositories import ConflictError, LocalEventRepository, NotFoundError


class CloudRepository(LocalEventRepository):
    # Inherited domain operations read/write via _load_bundle and _save_bundle.
    # Do not invoke LocalEventRepository.__init__: Lambda's code directory is read-only.
    def __init__(self, owner):
        self._lock = threading.RLock()
        self.owner = owner
        self.table = boto3.resource("dynamodb").Table(os.environ["DATA_TABLE"])
        self.bucket = os.environ["ARTIFACT_BUCKET"]
        self.s3 = boto3.client("s3")
        self.cache = {}
        self.heads = {}
        self.dirty = set()

    def key(self, sk):
        return {"PK": "USER#" + self.owner, "SK": sk}

    def get_item(self, sk):
        return self.table.get_item(Key=self.key(sk), ConsistentRead=True).get("Item")

    def put_blob(self, obj, category="events"):
        key = f"{category}/{self.owner}/{uuid.uuid4().hex}.json.gz"
        body = gzip.compress(json.dumps(obj, separators=(",", ":"), allow_nan=False).encode(), compresslevel=2)
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=body, ContentType="application/json",
                           ContentEncoding="gzip", IfNoneMatch="*")
        return key

    def read_blob(self, key):
        if key.split("/")[1] != self.owner:
            raise NotFoundError("Unknown artifact.")
        data = self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        return json.loads(gzip.decompress(data))

    def head(self, eid):
        if eid not in self.heads:
            self.heads[eid] = self.get_item("EVENT#" + eid)
        return self.heads[eid]

    def _load_bundle(self, event_id):
        if event_id not in self.cache:
            head = self.head(event_id)
            if not head:
                raise NotFoundError("Unknown event.")
            self.cache[event_id] = self.read_blob(head["blob"])
        return self.cache[event_id]

    def _save_bundle(self, event_id, bundle):
        self.head(event_id)
        bundle["event"]["ownerId"] = self.owner
        self.cache[event_id] = bundle
        self.dirty.add(event_id)

    def create_event(self, event, **kwargs):
        event.ownerId = self.owner
        return super().create_event(event, **kwargs)

    def flush(self, job_id=None):
        # One pointer swap publishes the entire mutation, including audit and guest changes.
        for eid in self.dirty:
            bundle = self.cache[eid]
            prev = self.heads[eid]
            item = {**self.key("EVENT#" + eid), "blob": self.put_blob(bundle),
                    "meta": json.dumps(bundle["event"]), "lastJob": job_id or ""}
            guard = dict(ConditionExpression="attribute_not_exists(PK)")
            if prev:
                guard = dict(ConditionExpression="#ptr = :old", ExpressionAttributeNames={"#ptr":"blob"},
                             ExpressionAttributeValues={":old": prev["blob"]})
            try:
                self.table.put_item(Item=item, **guard)
            except self.table.meta.client.exceptions.ConditionalCheckFailedException as exc:
                raise ConflictError("Event changed. Refresh and retry.") from exc
            self.heads[eid] = item
        self.dirty.clear()

    def list_events(self):
        args = {"KeyConditionExpression": Key("PK").eq("USER#" + self.owner) & Key("SK").begins_with("EVENT#"),
                "ConsistentRead": True}
        out = []
        while True:
            page = self.table.query(**args)
            out.extend(Event.model_validate_json(x["meta"]) for x in page["Items"])
            if not page.get("LastEvaluatedKey"):
                return out
            args["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def save_contract(self, event_id, contract):
        bundle = self._load_bundle(event_id)
        if bundle["contract"] != contract.model_dump():
            bundle["certificates"] = {}
            bundle["comparison"] = None
            bundle["simulationResults"] = {}
            for p in bundle["plans"].values():
                p["resilienceScore"] = None
                p["totalScenarios"] = 0
            bundle["event"]["version"] += 1
        return super().save_contract(event_id, contract)

    def save_job(self, job):
        job.updatedAt = datetime.now(timezone.utc).isoformat()
        self.table.put_item(Item={**self.key("JOB#" + job.jobId), "body": job.model_dump_json()})
        return job

    def get_job(self, job_id):
        record = self.get_item("JOB#" + job_id)
        if not record:
            raise NotFoundError("Unknown job.")
        return JobStatus.model_validate_json(record["body"])
