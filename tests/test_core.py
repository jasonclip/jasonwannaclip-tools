import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clipper_tools.highlight import find_candidates
from clipper_tools.ledger import add_campaign, add_clip, connect, estimated_earnings, log_warmup, report
from clipper_tools.models import Transcript
from clipper_tools.render import RenderOptions, build_filtergraph
from clipper_tools.media import MediaInfo
from clipper_tools.subtitles import ass_time, transcript_to_ass


def sample_transcript() -> Transcript:
    segments = []
    start = 0.0
    lines = [
        "Wait, nobody told you the truth about this place?",
        "I promised I would protect you, and I failed.",
        "Because the secret was never about the treasure at all.",
        "It was about the family we lost along the way.",
        "Finally, she realized the answer had been home all along.",
        "And that is why everyone remembers this scene forever.",
    ]
    for line in lines:
        words = []
        cursor = start
        for token in line.split():
            words.append({"text": token, "start": cursor, "end": cursor + 0.35})
            cursor += 0.4
        segments.append({"text": line, "start": start, "end": cursor, "words": words})
        start = cursor + 0.5
    return Transcript.from_dict({"language": "en", "segments": segments})


def test_ass_time():
    assert ass_time(0) == "0:00:00.00"
    assert ass_time(65.25) == "0:01:05.25"


def test_karaoke_ass_has_hook_and_highlight():
    ass = transcript_to_ass(sample_transcript(), "hormozi", hook="Nobody noticed this")
    assert "Style: Caption" in ass
    assert "NOBODY NOTICED THIS" in ass
    assert r"\kf" in ass
    assert "PlayResX: 1080" in ass


def test_highlight_candidates_snap_and_rank():
    candidates = find_candidates(sample_transcript(), min_seconds=8, max_seconds=30, limit=3)
    assert candidates
    assert candidates[0].total_score >= candidates[-1].total_score
    assert set(candidates[0].scores) == {
        "hook", "emotional_payoff", "quotability", "self_contained", "density"
    }


def test_filtergraph_modes():
    info = MediaInfo("in.mp4", 60, 1920, 1080, 30, True, "h264", "aac")
    for mode in ["crop", "blur", "fit", "split"]:
        graph, label = build_filtergraph(info, RenderOptions(mode=mode, zoom=1.1))
        assert label == "[vout]"
        assert "1080" in graph and "1920" in graph


def test_ledger_report(tmp_path=None):
    connection = connect(":memory:")
    campaign_id = add_campaign(
        connection, name="Example", platform="youtube", rate_per_1k=2.0, max_per_clip=600
    )
    add_clip(
        connection, campaign_id=campaign_id, title="Hook", platform="youtube",
        verified_views=50_000, rate_per_1k=2.0, status="posted",
    )
    log_warmup(
        connection, account="Jasonwannaclip", platform="youtube",
        session_date="2026-12-21", minutes=25, feed_in_niche=8, feed_total=12,
    )
    data = report(connection)
    assert data["total_estimated_earnings"] == 100.0
    assert data["warmup"][0]["best_feed_in_niche"] == 8
    assert estimated_earnings(1_000_000, 2.0, max_per_clip=600) == 600.0


def test_story_plan_is_contiguous():
    from clipper_tools.models import Segment, Transcript
    from clipper_tools.story import plan_story
    segs = [Segment(text=f"Line {i} about the hero saving the world.",
                    start=float(i * 5), end=float(i * 5 + 4)) for i in range(20)]
    plan = plan_story(Transcript(segments=segs, language="en"),
                      target_seconds=43, keywords=["hero", "world"])
    assert plan["internal_cuts"] == 0
    assert 40 <= plan["duration"] <= 46
    assert len(plan["beats"]) == 3
