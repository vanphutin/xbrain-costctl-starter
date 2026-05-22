"""cost — show cost of resources matching a tag, over the last N days."""
import boto3
from collections import defaultdict
from datetime import date, timedelta

from commands._common import parse_kv


def run(args):
    tag_key, tag_val = parse_kv(args.tag)
    end = date.today()
    start = end - timedelta(days=args.days)

    ce = boto3.client("ce", region_name="us-east-1")
    resp = ce.get_cost_and_usage(
        TimePeriod={"Start": str(start), "End": str(end)},
        Granularity="DAILY",
        Metrics=["UnblendedCost"],
        Filter={"Tags": {"Key": tag_key, "Values": [tag_val]}},
        GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
    )

    totals = defaultdict(float)
    for day in resp.get("ResultsByTime", []):
        for group in day.get("Groups", []):
            service = group["Keys"][0]
            amount = float(group["Metrics"]["UnblendedCost"]["Amount"])
            totals[service] += amount

    print(f"Cost for {args.tag} over last {args.days} days ({start} to {end}):")
    print("-" * 60)
    sorted_services = sorted(totals.items(), key=lambda x: x[1], reverse=True)
    for service, amount in sorted_services:
        print(f"  {service:<45} ${amount:>8.2f}")
    print("-" * 60)
    print(f"  {'TOTAL':<45} ${sum(totals.values()):>8.2f}")
