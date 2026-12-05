"""JSON API: dependent location dropdowns and the Python voice services."""
from flask import Blueprint, Response, current_app, jsonify, request

from ..extensions import db
from ..models import Location
from ..voice import parsing, stt, tts

bp = Blueprint("api", __name__, url_prefix="/api")


def _rows(q):
    return jsonify([{"id": l.id, "name_bn": l.name_bn, "name_en": l.name_en} for l in q.order_by(Location.name_en)])


@bp.get("/locations/divisions")
def divisions():
    return _rows(Location.query.filter_by(kind="division"))


@bp.get("/locations/districts")
def districts():
    return _rows(Location.query.filter_by(kind="district", parent_id=request.args.get("division_id", type=int)))


@bp.get("/locations/upazilas")
def upazilas():
    return _rows(Location.query.filter_by(kind="upazila", parent_id=request.args.get("district_id", type=int)))


@bp.get("/voice/status")
def voice_status():
    eng = current_app.config["VOICE_ENGINE"]
    return jsonify({"stt_engine": eng,
                    # server = local Python engine (whisper); browser = Chrome/Edge's built-in recognition (Google);
                    # none = typing only
                    "mode": "server" if eng == "whisper" else ("browser" if eng == "browser" else "none"),
                    "stt_ready": eng == "whisper",
                    "tts_python_ready": tts.available(),
                    "min_confidence": current_app.config["VOICE_MIN_CONFIDENCE"]})


def _locations_for(kind):
    return Location.query.filter(Location.kind.in_(["district", "upazila"])).all() if kind == "location" else None


def _enrich(res):
    """Add division/district ids to spoken place candidates so the dropdown chain can be filled."""
    for c in res.get("candidates", []):
        if c["kind"] == "upazila":
            dis = db.session.get(Location, c["parent_id"])
            c["district_id"], c["upazila_id"] = dis.id, c["id"]
            c["division_id"] = dis.parent_id
        else:
            c["district_id"], c["upazila_id"], c["division_id"] = c["id"], None, c["parent_id"]


@bp.post("/voice/parse")
def voice_parse():
    """Interpret a transcript (typed, or produced elsewhere). Never executes anything."""
    data = request.get_json(silent=True) or {}
    kind = data.get("kind", "text")
    res = parsing.interpret(kind, data.get("text", ""), _locations_for(kind),
                            current_app.config["VOICE_MIN_CONFIDENCE"], float(data.get("confidence", 1.0)))
    _enrich(res)
    return jsonify({"status": "recognized", **res})


@bp.post("/voice/transcribe")
def voice_transcribe():
    """Browser audio -> local Python speech engine -> structured result. The audio is deleted right away."""
    f = request.files.get("audio")
    kind = request.form.get("kind", "text")
    if not f:
        return jsonify({"status": "error", "message": "no_audio"}), 400
    try:
        text, conf = stt.transcribe_upload(f, current_app.config, "bn")
    except stt.EngineUnavailable as e:
        return jsonify({"status": "unavailable", "message": str(e)}), 501
    except Exception:
        current_app.logger.exception("speech recognition failed")
        return jsonify({"status": "error", "message": "recognition_failed"}), 500
    if not text:
        return jsonify({"status": "error", "message": "nothing_heard"}), 422
    res = parsing.interpret(kind, text, _locations_for(kind), current_app.config["VOICE_MIN_CONFIDENCE"], conf)
    _enrich(res)
    return jsonify({"status": "recognized", "text": text, **res})


@bp.post("/voice/tts")
def voice_tts():
    text = (request.get_json(silent=True) or {}).get("text", "")
    audio = tts.synthesize(text) if text else None
    if not audio:
        return jsonify({"status": "unavailable"}), 501
    return Response(audio, mimetype="audio/wav")
