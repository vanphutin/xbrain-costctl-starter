"""idle — (stretch) find idle EC2 instances by N-hour CPU average."""
import boto3
from datetime import datetime, timedelta, timezone
from statistics import mean


def _avg_cpu(cw, instance_id, hours):
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=hours)
    resp = cw.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=start,
        EndTime=end,
        Period=3600,
        Statistics=["Average"],
    )
    datapoints = resp.get("Datapoints", [])
    if not datapoints:
        return None
    return mean(dp["Average"] for dp in datapoints)


def run(args):
    ec2 = boto3.client("ec2")
    cw = boto3.client("cloudwatch")

    paginator = ec2.get_paginator("describe_instances")
    instances = []
    for page in paginator.paginate(Filters=[{"Name": "instance-state-name", "Values": ["running"]}]):
        for reservation in page["Reservations"]:
            for inst in reservation["Instances"]:
                tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}
                if tags.get("keep", "").lower() == "true":
                    continue
                instances.append((inst["InstanceId"], inst["InstanceType"]))

    print(f"Scanning running EC2 (excluding keep=true) — threshold {args.threshold}% over {args.hours}h:")
    print("-" * 78)

    idle = []
    for iid, itype in instances:
        avg = _avg_cpu(cw, iid, args.hours)
        if avg is None:
            label = "NO DATA"
            print(f"  {iid:<25} {itype:<12} cpu_{args.hours}h={label}")
        else:
            marker = "  <- IDLE" if avg < args.threshold else ""
            print(f"  {iid:<25} {itype:<12} cpu_{args.hours}h={avg:>6.2f}%{marker}")
            if avg < args.threshold:
                idle.append(iid)

    print("-" * 78)
    print(f"\nIdle: {len(idle)} instance(s): {idle}")
    if idle:
        print(f"Tip: combo with terminate →  ./costctl.py terminate ec2 --id <id>")
