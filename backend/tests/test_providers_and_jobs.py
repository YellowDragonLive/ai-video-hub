"""验证多模型 Provider 注册（MAGI-2 / Seedance）、任务提交流程、两阶段转成片与效果打标。"""

from __future__ import annotations

from pathlib import Path


def test_list_providers_has_magi2_first_and_seedance(isolated_env):
    client = isolated_env["client"]
    resp = client.post("/api/v1/providers/list")
    assert resp.status_code == 200
    items = resp.json()["items"]
    ids = [p["id"] for p in items]
    assert ids[0] == "magi2"
    assert "seedance" in ids
    assert items[0]["supports_draft_to_final"] is False
    assert items[1]["supports_draft_to_final"] is True


def test_magi2_submit_poll_and_rate_lifecycle(isolated_env):
    client = isolated_env["client"]
    exports_dir: Path = isolated_env["exports_dir"]
    vid = exports_dir / "color" / "demo_dance.mp4"
    vid.write_bytes(b"FAKE_MP4_HEADER_123456")

    r_sub = client.post(
        "/api/v1/jobs/submit",
        json={
            "provider_id": "magi2",
            "prompt": "【图像参考】参考图1定外形",
            "video_path": str(vid),
            "ratio": "9:16",
            "duration": 15,
        },
    )
    assert r_sub.status_code == 200
    job = r_sub.json()["job"]
    assert job["provider_id"] == "magi2"
    assert job["status"] == "running"

    # 第一次 poll -> running，第二次 poll -> final_done
    p1 = client.post("/api/v1/jobs/poll", json={"job_id": job["id"]})
    assert p1.status_code == 200 and p1.json()["job"]["status"] == "running"
    p2 = client.post("/api/v1/jobs/poll", json={"job_id": job["id"]})
    assert p2.status_code == 200
    done_job = p2.json()["job"]
    assert done_job["status"] == "final_done"
    assert len(done_job["output_videos"]) == 1
    assert Path(done_job["output_videos"][0]).is_file()

    # 效果打标
    r_rate = client.post(
        "/api/v1/jobs/rate",
        json={"job_id": job["id"], "rating": "good", "note": "MAGI-2 手部很稳"},
    )
    assert r_rate.status_code == 200
    assert r_rate.json()["job"]["rating"] == "good"


def test_seedance_two_stage_draft_to_final(isolated_env):
    client = isolated_env["client"]
    exports_dir: Path = isolated_env["exports_dir"]
    vid = exports_dir / "color" / "white_ref.mp4"
    vid.write_bytes(b"FAKE_WHITE_MP4")

    r_sub = client.post(
        "/api/v1/jobs/submit",
        json={
            "provider_id": "seedance",
            "prompt": "写实直拍",
            "video_path": str(vid),
            "draft": True,
        },
    )
    assert r_sub.status_code == 200
    jid = r_sub.json()["job"]["id"]

    client.post("/api/v1/jobs/poll", json={"job_id": jid})
    p2 = client.post("/api/v1/jobs/poll", json={"job_id": jid})
    draft_job = p2.json()["job"]
    assert draft_job["status"] == "draft_done"
    assert draft_job["draft_task_id"].startswith("draft_")

    # 转 1080P 正式成片
    r_pro = client.post("/api/v1/jobs/promote", json={"job_id": jid})
    assert r_pro.status_code == 200
    assert r_pro.json()["job"]["is_final"] is True

    client.post("/api/v1/jobs/poll", json={"job_id": jid})
    p_final = client.post("/api/v1/jobs/poll", json={"job_id": jid})
    assert p_final.json()["job"]["status"] == "final_done"
