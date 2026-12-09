import os
import json
import time

import boto3
from boto3.dynamodb.conditions import Key

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
SITES = [s.strip() for s in os.environ["SITES"].split(",") if s.strip()]
WINDOW = 24 * 3600  # last 24 hours


def site_summary(site):
    since = int(time.time()) - WINDOW
    resp = table.query(
        KeyConditionExpression=Key("site").eq(site) & Key("timestamp").gte(since),
        ScanIndexForward=False,  # newest first
    )
    items = resp.get("Items", [])
    if not items:
        return {"site": site, "status": "unknown"}

    latest = items[0]
    up_count = sum(1 for i in items if i["up"])
    history = [
        {"t": int(i["timestamp"]), "ms": int(i["response_ms"]), "up": i["up"]}
        for i in items[:60]
    ][::-1]

    return {
        "site": site,
        "up": latest["up"],
        "status_code": int(latest["status_code"]),
        "response_ms": int(latest["response_ms"]),
        "last_checked": int(latest["timestamp"]),
        "uptime_24h": round(100 * up_count / len(items), 2),
        "checks_24h": len(items),
        "history": history,
    }


def lambda_handler(event, context):
    data = {
        "generated_at": int(time.time()),
        "sites": [site_summary(s) for s in SITES],
    }
    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(data),
    }
