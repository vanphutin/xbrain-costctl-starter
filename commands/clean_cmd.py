"""clean — (stretch) bulk terminate resources matching a tag."""
import boto3

from commands._common import parse_kv


def _find_targets(tag_key, tag_val):
    ec2 = boto3.client("ec2")
    result = {"ec2": [], "volume": []}

    # Find EC2 instances
    paginator = ec2.get_paginator("describe_instances")
    filters = [{"Name": f"tag:{tag_key}", "Values": [tag_val]}]
    for page in paginator.paginate(Filters=filters):
        for reservation in page["Reservations"]:
            for inst in reservation["Instances"]:
                state = inst["State"]["Name"]
                if state not in ("terminated", "shutting-down"):
                    result["ec2"].append(inst["InstanceId"])

    # Find available EBS volumes
    vol_paginator = ec2.get_paginator("describe_volumes")
    for page in vol_paginator.paginate(Filters=filters):
        for vol in page["Volumes"]:
            if vol["State"] == "available":
                result["volume"].append(vol["VolumeId"])

    return result


def run(args):
    tag_key, tag_val = parse_kv(args.tag)
    targets = _find_targets(tag_key, tag_val)

    ec2_ids = targets["ec2"]
    vol_ids = targets["volume"]

    if not ec2_ids and not vol_ids:
        print("Nothing to clean.")
        return

    print(f"Would terminate: {len(ec2_ids)} EC2, {len(vol_ids)} volume(s) tagged {args.tag}")
    for iid in ec2_ids:
        print(f"  EC2: {iid}")
    for vid in vol_ids:
        print(f"  volume: {vid}")

    if not args.apply:
        print("(dry-run — pass --apply to actually terminate)")
        return

    ec2 = boto3.client("ec2")
    if ec2_ids:
        ec2.terminate_instances(InstanceIds=ec2_ids)
        print(f"Terminated {len(ec2_ids)} EC2 instance(s)")
    for vid in vol_ids:
        ec2.delete_volume(VolumeId=vid)
        print(f"Deleted volume {vid}")
