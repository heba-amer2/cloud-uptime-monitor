import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
sns = boto3.client("sns")
cloudwatch = boto3.client("cloudwatch")
TOPIC_ARN = os.environ["TOPIC_ARN"]
SITES = [s.strip() for s in os.environ["SITES"].split(",") if s.strip()]


def check(url):
    start = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SET472-Monitor"})
        with urllib.request.urlopen(req, timeout=10) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception:
        code = 0
    ms = int((time.time() - start) * 1000)
    return code, ms


def last_status(site):
    resp = table.query(
        KeyConditionExpression=Key("site").eq(site),
        ScanIndexForward=False,
        Limit=1,
    )
    items = resp.get("Items", [])
    return items[0]["up"] if items else None


def send_alert(site, up, code, ms):
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    if up:
        subject = "RECOVERED: " + site
        body = f"✅ {site} is back UP.\nStatus code: {code}\nResponse time: {ms} ms\nTime: {when}"
    else:
        subject = "DOWN: " + site
        body = f"🔴 {site} is DOWN.\nStatus code: {code}\nTime: {when}"
    sns.publish(TopicArn=TOPIC_ARN, Subject=subject[:100], Message=body)


def publish_metrics(results):
    data = [{
        "MetricName": "SitesDown",
        "Value": sum(1 for r in results if not r["up"]),
        "Unit": "Count",
    }]
    for r in results:
        if r["up"]:
            data.append({
                "MetricName": "ResponseTime",
                "Dimensions": [{"Name": "Site", "Value": r["site"]}],
                "Value": r["response_ms"],
                "Unit": "Milliseconds",
            })
    cloudwatch.put_metric_data(Namespace="UptimeMonitor", MetricData=data)


def lambda_handler(event, context):
    now = int(time.time())
    results = []
    for site in SITES:
        code, ms = check(site)
        up = 200 <= code < 400
        previous = last_status(site)

        changed = (previous is None and not up) or (previous is not None and previous != up)
        if changed:
            send_alert(site, up, code, ms)

        item = {"site": site, "timestamp": now, "status_code": code,
                "response_ms": ms, "up": up}
        table.put_item(Item=item)
        results.append({**item, "alert_sent": changed})

    publish_metrics(results)
    return {"checked": len(results), "results": results}
