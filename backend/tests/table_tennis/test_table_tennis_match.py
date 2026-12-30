"""From the rallies read to match.json: the points, their schema, the corrections, the bundle, the routes and the job of a
worker."""

import io
import json
import pickle
import time
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from table_tennis_rally import BEHIND, FPS, camera, film, read

from nitomatch import exchange
from nitomatch.sports.table_tennis import advice, analyse, bundle, cache, stats, worker
from nitomatch.sports.table_tennis.api import build_router
from nitomatch.sports.table_tennis.jobs import CORRECTABLE, TableTennisStore
from nitomatch.sports.table_tennis.table import LENGTH, Table

SCHEMA = Path(__file__).parents[3] / "schema" / "table_tennis.match.schema.json"
IDENT = "0123456789abcdef0123456789abcdef"
META = {"width": 1280, "height": 720, "fps": FPS, "duration_s": 30.0, "n_frames": 1500}
SAID = {"corners": BEHIND, "corners_t": 0.0, "names": ["Ana", "Bo"], "end_at_start": "A", "level": "club"}
TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool}


def wrong(value, schema, root, at="match"):
    """What breaks a schema's rule in `value`, for the few words of JSON Schema that ours uses; and the fields it does
    not declare."""
    if "$ref" in schema:
        schema = {**root["$defs"][schema["$ref"].rsplit("/", 1)[1]], **{k: v for k, v in schema.items() if k != "$ref"}}
    out = []
    if "anyOf" in schema and all(wrong(value, s, root, at) for s in schema["anyOf"]):
        out.append(f"{at}: none of the shapes allowed")
    if "const" in schema and value != schema["const"] or "enum" in schema and value not in schema["enum"]:
        out.append(f"{at}: {value!r}")
    kinds = schema.get("type")
    if kinds:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        fits = any(value is None if k == "null" else isinstance(value, TYPES[k]) for k in kinds)
        if not fits or (isinstance(value, bool) and "boolean" not in kinds):
            return [*out, f"{at}: {type(value).__name__}"]
    if isinstance(value, dict):
        out += [f"{at}.{k}: missing" for k in schema.get("required", []) if k not in value]
        for k, v in value.items():
            rule = schema.get("properties", {}).get(k, schema.get("additionalProperties"))
            if rule:
                out += wrong(v, rule, root, f"{at}.{k}")
            elif "properties" in schema and "position" not in schema["properties"]:
                out.append(f"{at}.{k}: not declared")
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 10**9):
            out.append(f"{at}: {len(value)} items")
        for i, v in enumerate(value):
            out += wrong(v, schema.get("items", {}), root, f"{at}[{i}]")
    return out


@pytest.fixture(scope="module")
def got():
    """Three rallies read, one after the other, as read_video() gives them."""
    cam = camera()
    cands, players, _ = film(cam, after=(0.95, LENGTH + 1.6, 0.25))
    n = len(cands) + 200
    many = [np.zeros((0, 3), np.float32)] * (3 * n)
    for k in range(3):
        many[k * n : k * n + len(cands)] = cands
    for name in ("pos", "bbox", "kpts", "seen"):
        x = getattr(players, name)
        x = np.concatenate([x, np.repeat(x[:, -1:], 200, axis=1)], axis=1)
        setattr(players, name, np.concatenate([x] * 3, axis=1))
    rallies = read(cam, many, players)
    assert len(rallies) == 3
    job = analyse.TableTennisSettings.from_dict(SAID)
    return {"key": analyse._events_key(job), "meta": META, "table": Table(np.array(BEHIND)), "cam": cam,
            "players": players, "fps": FPS, "size": [1280, 720], "rallies": rallies}  # fmt: skip


def build(got, **over):
    return analyse.build(got, analyse.TableTennisSettings.from_dict({**SAID, **over}))


def test_match_json_follows_its_schema(got):
    match = json.loads(json.dumps(build(got)))
    root = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert wrong(match, root, root) == []
    assert [p["winner"] for p in match["points"]] == [0, 0, 0]
    assert match["points"][0]["strokes"] == 5
    first = match["points"][0]["hits"]
    assert [h["side"] for h in first] == [0, 1, 0, 1, 0] and first[0]["kind"] == "serve"
    assert (first[-1]["landing"]["depth"], first[-1]["landing"]["lane"]) == ("long", "middle")


def test_the_owner_corrects_a_point(got):
    before = build(got)["points"]
    match = build(got, point_overrides={str(before[1]["t0"]): {"winner": "B"}, str(before[2]["t0"]): {"ignore": True}})
    assert [p["winner"] for p in match["points"]] == [0, 1]
    assert match["points"][1]["corrected"] and match["score"]["points"] == [1, 1]
    assert build(got, names=["", ""])["names"] == ["A", "B"]


def test_the_ends_say_who_is_who(got):
    assert [p["winner"] for p in build(got, end_at_start="B")["points"]] == [1, 1, 1]


def test_settings_are_checked():
    with pytest.raises(ValueError):
        analyse.TableTennisSettings.from_dict({"corners": BEHIND[:3]})
    with pytest.raises(ValueError):
        analyse.TableTennisSettings.from_dict({**SAID, "games_to_win": 9})
    with pytest.raises(ValueError):
        analyse.TableTennisSettings.from_dict({**SAID, "level": "olympic"})


# ------------------------------------------------------------------ statistics and advice
def test_each_point_belongs_to_a_phase_of_each_player():
    assert stats.phase(1, serving=True) == stats.phase(3, serving=True) == "serve_attack"
    assert stats.phase(1, serving=False) == stats.phase(4, serving=False) == "receive_attack"
    assert stats.phase(5, serving=True) == stats.phase(6, serving=False) == "rally"
    assert stats.own_last(4, serving=True) == 3


def hit(n, side, depth="half_long"):
    return {"n": n, "side": side, "end": side, "landing": {"depth": depth, "lane": "middle"}}


def lost_point(i, server, winner, how, *depths):
    """A rally where the players hit in turn, each stroke landing at a depth."""
    hits = [hit(k + 1, (server + k) % 2, d) for k, d in enumerate(depths)]
    before = {"points": [0, 0]}
    return {"id": i, "server": server, "winner": winner, "how": how, "strokes": len(hits), "hits": hits,
            "score_before": before, "t0": i, "t1": i + 0.5}  # fmt: skip


def test_each_point_lost_is_told_by_how_it_was_lost():
    points = [
        lost_point(0, 0, 1, "serve_fault", "short"),
        lost_point(1, 1, 1, "net", "long", "short"),  # the serve touched and missed, deep or not
        lost_point(2, 0, 1, "out", "short", "long", "short"),
        lost_point(3, 0, 1, "net", "short", "short", "short"),
        lost_point(4, 0, 1, "winner", "short", "long"),
        lost_point(5, 0, 1, None, "short", "long", "short"),  # the score tells who won, not how
        lost_point(6, 0, 0, "winner", "short"),
    ]
    st = stats.compute(points)
    assert st["0"]["lost"] == {"serve": [0], "receive": [1], "deep": [2], "other": [3], "beaten": [4], "unread": [5]}
    assert st["1"]["lost"] == {"serve": [], "receive": [], "deep": [], "other": [], "beaten": [6], "unread": []}
    assert st["0"]["deep_failed"] == stats.ratio(2, 2)  # the one not read counts on neither side
    assert st["0"]["other_failed"] == stats.ratio(1, 1)


def test_advice_leads_with_what_costs_points_and_lists_them():
    points = [lost_point(i, 0, 1, "out", "short", "long", "short") for i in range(12)]
    points += [lost_point(i, 0, 0, "out", "short", "long", "short", "short") for i in range(12, 24)]
    points += [lost_point(i, 0, 0, "out", "short", "short", "short", "short") for i in range(24, 48)]
    said = [a for a in advice.advise(stats.compute(points), "club", 3, points)["0"] if a["kind"] == "work"]
    assert said[0]["id"] == "deep_balls_not_returned"
    assert said[0]["points"] == list(range(12)) and said[0]["cost"] == round((0.5 - 0.15) * 24, 1)
    costs = [a["cost"] for a in said]
    assert costs == sorted(costs, reverse=True)
    assert said[0]["fr"]["title"] == "Remettez les balles longues"
    assert "50 %" in said[0]["fr"]["finding"] and "0 %" in said[0]["fr"]["finding"]


def test_every_rule_has_its_texts_and_its_figure(got):
    kb = advice.knowledge()
    figures = advice._figures(build(got)["stats"]["0"], 1)
    for name, rule in kb["rules"].items():
        assert rule["figure"] in figures and len(rule["limits"]) == len(advice.LEVELS), name
        for lang in advice.LANGS:
            assert set(rule[lang]) == set(advice.PARTS), name


def test_missed_serves_are_advised_in_both_languages(got):
    st = build(got)["stats"]["0"]
    st["serve_faults"] = stats.ratio(5, 20)
    said = {a["id"]: a for a in advice.for_player(st, "club")}
    assert "25 %" in said["serve_faults_high"]["fr"]["finding"]
    assert "25%" in said["serve_faults_high"]["en"]["finding"]
    st["serve_faults"] = stats.ratio(1, 4)  # too few serves to say anything
    assert "serve_faults_high" not in {a["id"] for a in advice.for_player(st, "club")}


# ------------------------------------------------------------------ files, routes, worker
def write_video(path):
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (320, 180))
    for _ in range(60):
        out.write(np.full((180, 320, 3), 90, np.uint8))
    out.release()


@pytest.fixture
def analysed(got, tmp_path):
    out = tmp_path / "made"
    out.mkdir()
    cache.save(out, got)
    np.savez_compressed(out / "tracks.npz", **got["players"].arrays(), fps=FPS)
    match = build(got)
    match["video"].update(offset_s=1.0, source="final.mp4")
    match["timings"] = {"render_s": 7.0}
    (out / "match.json").write_text(json.dumps(match), encoding="utf-8")
    return out


def client(store):
    app = FastAPI()
    app.include_router(build_router(store))
    return TestClient(app)


def test_a_match_opened_elsewhere_is_corrected_without_its_video(analysed, tmp_path):
    videos = tmp_path / "storage"
    videos.mkdir()
    write_video(videos / "final.mp4")
    bundle.export(analysed, SAID, META, "final.mp4", "job-1", videos / "analysis.zip")
    store = TableTennisStore(tmp_path / "data", [videos])
    web, url = client(store), "/api/table-tennis"
    asked = {"bundle": str(videos / "analysis.zip"), "video": str(videos / "final.mp4"), "name": IDENT}
    job = web.post(f"{url}/import/local", json=asked).json()
    assert job["id"] == IDENT and job["status"] == "done"
    assert web.post(f"{url}/import/local", json=asked).status_code == 409

    (videos / "final.mp4").unlink()  # the server no longer keeps it
    t0 = web.get(f"{url}/jobs/{IDENT}/match.json").json()["points"][0]["t0"]
    refused = web.post(f"{url}/jobs/{IDENT}/correct", json={"game_scores": [[11, 10]]})
    assert refused.status_code == 400 and "game" in refused.json()["detail"]
    said = {"point_overrides": {str(t0): {"winner": "B"}}}
    assert web.post(f"{url}/jobs/{IDENT}/correct", json=said).status_code == 200
    for _ in range(200):
        if store.get(IDENT)["status"] == "done":
            break
        time.sleep(0.02)
    match = web.get(f"{url}/jobs/{IDENT}/match.json").json()
    assert [p["winner"] for p in match["points"]] == [1, 0, 0]
    assert match["video"]["offset_s"] == 1.0 and match["video"]["source"] == "final.mp4"

    again = web.get(f"{url}/jobs/{IDENT}/bundle")
    (videos / "edited.zip").write_bytes(again.content)
    assert exchange.read(videos / "edited.zip", "table_tennis")["kind"] == "analysis"


class Trap:
    def __reduce__(self):
        return (print, ("called",))


def test_a_points_file_can_only_hold_what_the_engine_writes(tmp_path, capsys):
    (tmp_path / cache.NAME).write_bytes(pickle.dumps({"key": {}, "rallies": Trap()}))
    assert cache.load(tmp_path) is None
    assert capsys.readouterr().out == ""


def test_routes(tmp_path, monkeypatch):
    monkeypatch.delenv("NITOMATCH_SERVICE_TOKEN", raising=False)
    web = client(TableTennisStore(tmp_path / "data"))
    assert web.get("/api/table-tennis/jobs").json() == []
    files = {"file": ("notes.txt", io.BytesIO(b"x"), "text/plain")}
    assert web.post("/api/table-tennis/jobs", files=files).status_code == 400
    assert web.get("/api/table-tennis/jobs/abcdef123456").status_code == 404
    assert "point_overrides" in CORRECTABLE and "corners" not in CORRECTABLE


def test_a_video_is_sent_as_the_body_of_the_request(tmp_path, monkeypatch):
    monkeypatch.delenv("NITOMATCH_SERVICE_TOKEN", raising=False)
    store = TableTennisStore(tmp_path / "data")
    web, url = client(store), "/api/table-tennis/jobs"
    write_video(tmp_path / "final.mp4")
    video = (tmp_path / "final.mp4").read_bytes()
    sent = web.put(url, params={"name": "final.mp4"}, content=video)
    assert sent.status_code == 201 and sent.json()["meta"]["width"] == 320
    assert (store.dir(sent.json()["id"]) / "input.mp4").read_bytes() == video
    assert web.put(url, params={"name": "notes.txt"}, content=b"x").status_code == 400
    assert web.put(url, params={"name": "a.mp4"}, content=b"not a video").status_code == 400
    assert [job["id"] for job in store.list()] == [sent.json()["id"]] and len(list(store.root.iterdir())) == 1


def test_a_worker_sends_the_video_the_results_and_the_bundle(analysed, tmp_path, monkeypatch):
    def run(video, folder, asked, progress):
        for name in bundle.FILES:
            (folder / name).write_bytes((analysed / name).read_bytes())
        (folder / "output.mp4").write_bytes(b"drawn")
        return json.loads((analysed / "match.json").read_text(encoding="utf-8"))

    monkeypatch.setattr(analyse, "run", run)
    job = {"id": "job-1", "video": {"url": "https://x", "name": "a.mov"}, "settings": {**SAID, "name": "Final"}}
    folder = tmp_path / "work"
    folder.mkdir()
    sent, match = worker.analyse(job, folder, lambda url, path, size: write_video(path), lambda *a: None)
    assert [name for name, _, _ in sent] == ["output.mp4", "match.json", "analysis.zip"]
    assert exchange.read(sent[2][1], "table_tennis")["name"] == "Final"
    said = worker.summary(match)
    assert said["players"][0]["name"] == "Ana" and said["players"][0]["points_won"] == 3
    assert said["points"] == 3 and said["longest_rally"] == 5
    with pytest.raises(worker.JobError, match="corners"):
        worker.analyse({**job, "settings": {"corners": []}}, folder, None, lambda *a: None)
