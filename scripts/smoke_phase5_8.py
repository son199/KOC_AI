import json
import urllib.request
import urllib.error
import time
import subprocess
import sys

BASE = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json"}


def http_post(path, payload):
    url = BASE + path
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=HEADERS, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def http_get(path):
    url = BASE + path
    req = urllib.request.Request(url, headers=HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def run_sql(sql):
    try:
        cmd = ["docker", "exec", "-i", "dn2-db-1", "psql", "-U", "koc_user", "-d", "koc_studio", "-c", sql]
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True)
        print("PSQL OK:\n", out)
        return True
    except subprocess.CalledProcessError as e:
        print("PSQL FAIL:\n", e.output)
        return False


if __name__ == "__main__":
    try:
        print("1) Create KOC")
        koc_payload = {
            "name": "smoke-test-koc",
            "market": "VN",
            "gender": "female",
            "age_range": "25-34",
            "main_niche": "beauty",
            "audience": ["young"],
            "personality": ["friendly"],
            "expertise_level": "intermediate",
            "content_style": "review"
        }
        created = http_post("/api/v1/kocs/", koc_payload)
        koc_id = created.get("id")
        print("Created KOC id:", koc_id)

        print("\n2) Score script")
        script = {
            "title": "Automated Smoke Test Script",
            "total_estimated_seconds": 45,
            "segments": [
                {"index": 0, "role": "hook", "text": "Hook: Amazing product!", "estimated_seconds": 5, "visual_hint": "closeup", "emotion": "energetic"},
                {"index": 1, "role": "product", "text": "Show product features and CTA", "estimated_seconds": 40, "visual_hint": "product_shot", "emotion": "neutral"}
            ],
            "full_script": "Hook: Amazing product! Show product features and CTA",
            "hook": "Hook: Amazing product!",
            "cta": "Buy now",
            "compliance_notes": [],
            "missing_evidence_warnings": []
        }
        score = http_post(f"/api/v1/scripts/{koc_id}/score", script)
        print("Score result:", json.dumps(score, indent=2))

        print("\n3) Confirm script")
        confirm_payload = {
            "script_filename": "smoke_manual_script.json",
            "score_report": {"hook_score": 80, "clarity_score": 80, "trust_score": 80, "cta_score": 80, "compliance_score": 80, "overall_score": 80, "issues": [], "suggestions": []}
        }
        conf = http_post(f"/api/v1/scripts/{koc_id}/confirm", confirm_payload)
        print("Confirm response:", json.dumps(conf, indent=2))

        print("\n4) Update DB phases (2,3,6 -> passed)")
        sql = "UPDATE koc_profiles SET phase_status = phase_status || '{""phase_2"":""passed"", ""phase_3"":""passed"", ""phase_6"":""passed""}'::jsonb WHERE id = '%s';" % koc_id
        run_sql(sql)

        print("\n5) Dispatch generate-test-video")
        gen_payload = {"use_confirmed_script": True, "background_style": "studio", "caption_style": "tiktok", "duration_limit_seconds": 45}
        gen = http_post(f"/api/v1/videos/{koc_id}/generate-test-video", gen_payload)
        print("Dispatch response:", json.dumps(gen, indent=2))
        task_id = gen.get("task_id")

        if not task_id:
            print("No task_id returned; exiting.")
            sys.exit(1)

        print("\n6) Poll task status (max 120s)")
        status = None
        for i in range(40):
            try:
                st = http_get(f"/api/v1/videos/{koc_id}/status/{task_id}")
                status = st
                print("poll", i, st)
                if st.get("status") in ("SUCCESS", "FAILURE", "success", "failure"):
                    break
            except Exception as e:
                print("poll error:", e)
            time.sleep(3)

        print("\n7) Fetch manifest & readiness")
        try:
            manifest = http_get(f"/api/v1/videos/{koc_id}/manifest")
            print("Manifest:", json.dumps(manifest, indent=2))
        except Exception as e:
            print("Manifest fetch failed:", e)

        try:
            readiness = http_get(f"/api/v1/packages/{koc_id}/readiness")
            print("Readiness:", json.dumps(readiness, indent=2))
        except Exception as e:
            print("Readiness check failed:", e)

    except urllib.error.HTTPError as he:
        print("HTTP error:", he.code, he.read().decode())
    except Exception as exc:
        print("Exception:", exc)
