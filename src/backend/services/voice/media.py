"""EP-010 / MEDIA-006 / MEDIA-008 장면·캐릭터 미디어 선택.
원칙: (1) 다른 성별 variant 리소스와 섞이지 않는다 (2) 파일이 없으면 해당 레이어만 빼고 진행한다."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from backend.services.voice.characters import get_variant
from backend.core.voice_config import settings

GENRES = {"horror", "comedy", "romance", "action", "sf", "drama", "thriller", "animation"}


@lru_cache
def manifest() -> dict:
    return json.loads((settings.data_dir / "scene_media.json").read_text(encoding="utf-8"))


def _resolve(rel: str, root: Path) -> str | None:
    p = root / rel
    return str(p) if p.exists() else None


def _pack(block: dict, root: Path, fmt: dict) -> dict:
    missing, layers = [], []
    for layer in block.get("layers", []):
        rel = layer["file"].format(**fmt)
        path = _resolve(rel, root)
        if path:
            layers.append({**layer, "file": path})
        else:
            missing.append(rel)
    bg_rel = block.get("background_image", "").format(**fmt)
    bg = _resolve(bg_rel, root) if bg_rel else None
    if bg_rel and not bg:
        missing.append(bg_rel)
    sfx_rel = block.get("transition_sfx")
    sfx = _resolve(sfx_rel.format(**fmt), root) if sfx_rel else None
    return {"background_image": bg, "layers": layers, "transition_sfx": sfx,
            "duck_to": block.get("duck_to", 0.3), "missing": missing}


def scene_media(episode: str, turn: int = 1, genre: str | None = None, root: Path | None = None) -> dict:
    """episode: EP1|EP2|EP3, turn: 1~5. EP2는 1턴=영화관 퇴장, 2~5턴=공원 산책."""
    root = root or settings.assets_dir
    ep = manifest()["episodes"][episode]
    g = genre if genre in GENRES else "drama"
    fmt = {"genre": g}
    if "phases" in ep:
        phase = next((ph for ph in ep["phases"] if turn in ph["turns"]), ep["phases"][-1])
        out = _pack(phase, root, fmt) | {"phase": phase["phase"]}
        poster_rel = ep["movie_posters"].get(g)
        out["movie_poster"] = _resolve(poster_rel, root) if poster_rel else None
        out["genre"] = g
    else:
        out = _pack(ep, root, fmt) | {"phase": "main"}
    return out | {"scene_id": ep["scene_id"], "place": ep["place"], "game_time": ep["game_time"]}


def intro_media(variant_id: str, lang: str = "ko", root: Path | None = None) -> dict:
    """캐릭터 소개: 언어별 영상 → ko 영상 → 언어별 음성 → ko 음성 → portrait만 순으로 대체."""
    root = root or settings.assets_dir
    v = get_variant(variant_id)
    tpl = manifest()["intro"]
    candidates = []
    for l in dict.fromkeys([lang, "ko"]):
        candidates.append(("video", tpl["video"].format(variant_id=variant_id, lang=l), l))
    for l in dict.fromkeys([lang, "ko"]):
        candidates.append(("audio", tpl["audio"].format(variant_id=variant_id, lang=l), l))
    for kind, rel, l in candidates:
        path = _resolve(rel, root)
        if path:
            return {"kind": kind, "file": path, "lang": l, "portrait": _resolve(v.portrait, root),
                    "fallback_used": l != lang, "variant_id": variant_id, "name": v.name}
    return {"kind": "image", "file": None, "lang": lang, "portrait": _resolve(v.portrait, root),
            "fallback_used": True, "variant_id": variant_id, "name": v.name, "tts_text": v.self_intro_ko}


def ending_stinger(choice: str, root: Path | None = None) -> str | None:
    """choice: A_continue | B_stop | C_friend"""
    rel = manifest()["episodes"]["EP3"]["ending_stingers"].get(choice)
    return _resolve(rel, root or settings.assets_dir) if rel else None


def asset_checklist(root: Path | None = None) -> list[dict]:
    """제작해야 할 전체 자산 목록 + 존재 여부(D04-5 준비 현황판)."""
    root = root or settings.assets_dir
    m, rows = manifest(), []

    def add(cat, rel):
        rows.append({"category": cat, "path": rel, "exists": (root / rel).exists()})

    for ep_id, ep in m["episodes"].items():
        blocks = ep.get("phases", [ep])
        for b in blocks:
            for g in (GENRES if "{genre}" in json.dumps(b) else [None]):
                fmt = {"genre": g}
                if b.get("background_image"):
                    add(f"{ep_id}/image", b["background_image"].format(**fmt))
                for layer in b.get("layers", []):
                    add(f"{ep_id}/audio", layer["file"].format(**fmt))
                if b.get("transition_sfx"):
                    add(f"{ep_id}/sfx", b["transition_sfx"])
        for g, rel in ep.get("movie_posters", {}).items():
            if not g.startswith("_"):
                add(f"{ep_id}/poster", rel)
        for rel in ep.get("ending_stingers", {}).values():
            add("ending/sfx", rel)
    from backend.services.voice.characters import variants
    for vid, v in variants().items():
        add("character/portrait", v.portrait)
        for lang in settings.supported_langs:
            add("character/intro_audio", m["intro"]["audio"].format(variant_id=vid, lang=lang))
    # 중복 제거
    seen, uniq = set(), []
    for r in rows:
        if r["path"] not in seen:
            seen.add(r["path"]), uniq.append(r)
    return uniq
