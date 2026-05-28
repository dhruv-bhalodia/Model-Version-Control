import threading

import requests


def send_slack_alert(webhook_url: str, version_id: str, feature: str, stats: dict) -> None:
    """Fire-and-forget Slack alert."""
    threading.Thread(target=_post, args=(webhook_url, version_id, feature, stats), daemon=True).start()


def _post(webhook_url: str, version_id: str, feature: str, stats: dict) -> None:
    score = stats.get("drift_score", 0)
    payload = {
        "blocks": [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": f"Drift Detected — {version_id[:8]}"},
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"*Feature:* `{feature}`\n"
                        f"*Test:* {stats.get('stattest_name', 'unknown')}\n"
                        f"*Score:* {score:.4f} (threshold: {stats.get('threshold', 0):.4f})\n\n"
                        f"Run: `mlvc diff <prev> <current>` to investigate."
                    ),
                },
            },
        ]
    }
    try:
        requests.post(webhook_url, json=payload, timeout=5)
    except Exception:
        pass
