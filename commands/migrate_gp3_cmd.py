"""migrate-gp3 — (stretch) plan or apply gp2 → gp3 EBS migration."""
import boto3

GP2_PRICE = 0.10
GP3_PRICE = 0.08


def run(args):
    ec2 = boto3.client("ec2")

    filters = [{"Name": "volume-type", "Values": ["gp2"]}]
    if args.volume_id:
        filters.append({"Name": "volume-id", "Values": [args.volume_id]})

    paginator = ec2.get_paginator("describe_volumes")
    volumes = []
    for page in paginator.paginate(Filters=filters):
        volumes.extend(page["Volumes"])

    if not volumes:
        print("No gp2 volumes found.")
        return

    price_delta = GP2_PRICE - GP3_PRICE
    print(f"gp2 volumes (price delta ${price_delta:.3f}/GB-month):")
    print("-" * 78)

    total_savings = 0.0
    for vol in volumes:
        vid = vol["VolumeId"]
        size = vol["Size"]
        savings = size * price_delta
        total_savings += savings
        attachments = vol.get("Attachments", [])
        attached = attachments[0]["InstanceId"] if attachments else "(none)"
        print(f"  {vid:<25} {size:>5}GB  attached={attached:<20} ${savings:.2f}/mo savings")

    print("-" * 78)

    if not args.apply:
        print(f"\n(dry-run — pass --apply --volume-id <id> to migrate one, or --apply to migrate ALL)")
        print(f"Total potential savings: ${total_savings:.2f}/mo")
        return

    for vol in volumes:
        vid = vol["VolumeId"]
        ec2.modify_volume(VolumeId=vid, VolumeType="gp3", Iops=3000, Throughput=125)
        print(f"  → modify_volume issued for {vid} (gp3, 3000 IOPS, 125 MiB/s)")

    print("\nVolume(s) entering 'modifying' → 'optimizing' state. App stays online.")
    print("Use `costctl list volume` after ~30 minutes to confirm 'in-use' + gp3.")
