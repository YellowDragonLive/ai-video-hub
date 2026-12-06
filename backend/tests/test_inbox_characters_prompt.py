"""验证 VMD Studio 导出包收件箱扫描、角色参考图 CRUD 与提示词生成/迭代。"""

from __future__ import annotations

from pathlib import Path


def test_inbox_scan_pairs_vmd_video_and_audio(isolated_env):
    client = isolated_env["client"]
    exports_dir: Path = isolated_env["exports_dir"]
    vid = exports_dir / "color" / "彩色_生成_星夜梦_0s_15s.mp4"
    aud = exports_dir / "color" / "彩色_生成_星夜梦_0s_15s.mp4.wav"
    vid.write_bytes(b"MP4_BYTES")
    aud.write_bytes(b"WAV_BYTES")

    resp = client.post("/api/v1/inbox/scan", json={"limit": 10})
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 1
    assert items[0]["name"] == vid.name
    assert items[0]["audio_name"] == aud.name
    assert items[0]["bucket"] == "color"

    # 校验受控媒体流允许读取且阻止路径穿越
    ok_media = client.get("/api/v1/media/raw", params={"path": str(vid)})
    assert ok_media.status_code == 200 and ok_media.content == b"MP4_BYTES"
    bad_media = client.get("/api/v1/media/raw", params={"path": "C:/Windows/win.ini"})
    assert bad_media.status_code == 404


def test_characters_crud_and_prompt_draft_refine(isolated_env):
    client = isolated_env["client"]
    r_c = client.post(
        "/api/v1/characters/create",
        json={"name": "星夜梦", "bio": "元气甜美舞台偶像", "color": "#f472b6"},
    )
    assert r_c.status_code == 200
    cid = r_c.json()["character"]["id"]

    r_up = client.post(
        "/api/v1/characters/upload-asset",
        data={"character_id": cid, "asset_type": "look", "note": "校服全身"},
        files={"file": ("uniform.png", b"\x89PNG\r\n\x1a\nFAKE", "image/png")},
    )
    assert r_up.status_code == 200
    aid = r_up.json()["asset"]["id"]

    r_draft = client.post(
        "/api/v1/prompt/draft",
        json={
            "character_id": cid,
            "style": "K-pop MV",
            "image_count": 1,
            "video_name": "demo.mp4",
            "provider_id": "magi2",
        },
    )
    assert r_draft.status_code == 200
    prompt_txt = r_draft.json()["prompt"]
    assert "星夜梦" in prompt_txt and "【图像参考】" in prompt_txt and "MAGI2" in prompt_txt

    r_ref = client.post(
        "/api/v1/prompt/refine",
        json={"current_prompt": prompt_txt, "instruction": "改成古风夜景灯笼氛围"},
    )
    assert r_ref.status_code == 200
    assert "古风夜景灯笼氛围" in r_ref.json()["prompt"]

    assert client.post("/api/v1/characters/delete-asset", json={"character_id": cid, "asset_id": aid}).json()["ok"] is True
    assert client.post("/api/v1/characters/delete", json={"character_id": cid}).json()["ok"] is True
