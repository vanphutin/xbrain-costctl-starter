"""list — list AWS resources by type, filter by tag / missing-tag."""
import boto3
from botocore.exceptions import ClientError

from commands._common import parse_kv, tags_to_dict, tags_match


def _list_ec2(want, missing):
    ec2 = boto3.client("ec2")
    rows = []
    paginator = ec2.get_paginator("describe_instances")
    for page in paginator.paginate():
        for reservation in page["Reservations"]:
            for inst in reservation["Instances"]:
                state = inst["State"]["Name"]
                if state in ("terminated", "shutting-down"):
                    continue
                tags = tags_to_dict(inst.get("Tags", []))
                if tags_match(tags, want, missing):
                    rows.append((inst["InstanceId"], inst["InstanceType"], state, tags))
    return rows


def _list_rds(want, missing):
    rds = boto3.client("rds")
    rows = []
    resp = rds.describe_db_instances()
    for db in resp["DBInstances"]:
        arn = db["DBInstanceArn"]
        tag_resp = rds.list_tags_for_resource(ResourceName=arn)
        tags = tags_to_dict(tag_resp.get("TagList", []))
        if tags_match(tags, want, missing):
            rows.append((db["DBInstanceIdentifier"], db["DBInstanceClass"], db["DBInstanceStatus"], tags))
    return rows


def _list_s3(want, missing):
    s3 = boto3.client("s3")
    rows = []
    for bucket in s3.list_buckets().get("Buckets", []):
        name = bucket["Name"]
        try:
            tag_resp = s3.get_bucket_tagging(Bucket=name)
            tags = tags_to_dict(tag_resp.get("TagSet", []))
        except ClientError:
            tags = {}
        if tags_match(tags, want, missing):
            rows.append((name, "bucket", "active", tags))
    return rows


def _list_volume(want, missing):
    ec2 = boto3.client("ec2")
    rows = []
    paginator = ec2.get_paginator("describe_volumes")
    for page in paginator.paginate():
        for vol in page["Volumes"]:
            tags = tags_to_dict(vol.get("Tags", []))
            if tags_match(tags, want, missing):
                label = f"{vol['VolumeType']}-{vol['Size']}GB"
                rows.append((vol["VolumeId"], label, vol["State"], tags))
    return rows


DISPATCH = {
    "ec2": _list_ec2,
    "rds": _list_rds,
    "s3": _list_s3,
    "volume": _list_volume,
}


def run(args):
    want = [parse_kv(t) for t in args.tag]
    missing = args.missing_tag

    rows = DISPATCH[args.type](want, missing)

    tag_str = ", ".join(f"{k}={v}" for k, v in want) if want else "(no tag filter)"
    missing_str = ", ".join(f"missing:{k}" for k in missing)
    filter_desc = ", ".join(filter(None, [tag_str if want else "", missing_str]))
    header = f"{args.type.upper()} {filter_desc or 'all'} - {len(rows)} found:"
    print(header)
    print("-" * 78)
    for row in rows:
        tags_display = ", ".join(f"{k}={v}" for k, v in row[3].items())
        print(f"  {row[0]:<40} {row[1]:<15} {row[2]:<15} {tags_display}")
