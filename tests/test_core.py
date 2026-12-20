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


def test_pro_grades_and_chains():
    from clipper_tools.pro import AUDIO_CHAINS, GRADES, audio_chain_filters, grade_filters
    assert len(GRADES) >= 8 and len(AUDIO_CHAINS) >= 3
    assert grade_filters("teal-orange") and audio_chain_filters("dialogue")
    try:
        grade_filters("nope"); assert False
    except ValueError:
        pass


def test_lut_validation(tmp_path=None):
    import tempfile
    from pathlib import Path
    from clipper_tools.pro import lut_filter, validate_lut
    n = 2
    rows = "\n".join(f"{r} {g} {b}" for b in (0, 1) for g in (0, 1) for r in (0, 1))
    with tempfile.TemporaryDirectory() as d:
        cube = Path(d) / "id.cube"
        cube.write_text(f'TITLE "id"\nLUT_3D_SIZE {n}\n{rows}\n')
        assert validate_lut(cube)["valid"]
        assert "interp=tetrahedral" in lut_filter(cube)
        cube.write_text("LUT_3D_SIZE 17\n0 0 0\n")
        try:
            validate_lut(cube); assert False
        except ValueError:
            pass


def test_smooth_crop_path_and_snap():
    from clipper_tools.pro import smooth_crop_path, snap_to_beat
    jitter = [(0.5 + (0.03 if i % 2 else -0.03), 0.5) for i in range(30)]
    path = smooth_crop_path(jitter)
    steps = [abs(path[i][0] - path[i - 1][0]) for i in range(1, len(path))]
    assert max(steps) <= 0.02 and abs(path[-1][0] - 0.5) < 0.03
    assert snap_to_beat(1.02, [0.5, 1.0, 1.5]) == 1.0
    assert snap_to_beat(1.30, [0.5, 1.0, 1.5], max_shift=0.1) == 1.30


def test_caption_styles_and_accent():
    from clipper_tools.subtitles import STYLES
    assert {"boxed", "highlight-box", "typewriter", "lower-third"} <= set(STYLES)
    ass = transcript_to_ass(sample_transcript(), "boxed", accent_words=["secret"])
    assert ",3," in ass  # opaque box border style
    assert r"\1c&H0000D7FF&" in ass


def test_pack_transcript_marks_gaps():
    from clipper_tools.pro import pack_transcript
    packed = pack_transcript(sample_transcript())
    assert "[gap" in packed and "nobody told you" in packed


def test_grade_before_captions_in_filtergraph():
    info = MediaInfo("in.mp4", 60, 1920, 1080, 30, True, "h264", "aac")
    graph, _ = build_filtergraph(info, RenderOptions(
        grade="warm-film", grain=6, subtitles="clip.ass", zoom=1.1))
    assert graph.index("curves") < graph.index("noise=") < graph.index("subtitles=")
    assert "pow(min(t/" in graph  # smoothstep easing, not linear


def test_hdr_and_safe_zone():
    from clipper_tools.pro import check_safe_zone
    hdr = MediaInfo("in.mp4", 60, 3840, 2160, 24, True, "hevc", "aac",
                    color_transfer="smpte2084", color_primaries="bt2020")
    assert hdr.is_hdr
    graph, _ = build_filtergraph(hdr, RenderOptions())
    assert "tonemap=tonemap=hable" in graph
    sdr = MediaInfo("in.mp4", 60, 1920, 1080, 30, True, "h264", "aac",
                    color_transfer="bt709", color_primaries="bt709")
    assert not sdr.is_hdr
    assert "tonemap" not in build_filtergraph(sdr, RenderOptions())[0]
    assert check_safe_zone(80, 1300, 800, 100)["safe"]
    assert not check_safe_zone(200, 1500, 800, 100)["safe"]


def test_caption_margin_face_aware():
    from clipper_tools.subtitles import caption_margin_v
    assert caption_margin_v(0.35, 0.25) == 430          # face high: default
    assert caption_margin_v(0.72, 0.30) > 800           # face low: move up
    assert caption_margin_v(0.95, 0.40) <= 1920 - 320   # clamped to safe zone


def test_yunet_checksum_pinned():
    from clipper_tools.vision import YUNET_SHA256, YUNET_URL
    assert len(YUNET_SHA256) == 64 and "opencv_zoo" in YUNET_URL


def test_jl_cut_graph():
    from clipper_tools.pro import join_clips
    import subprocess, tempfile, os
    with tempfile.TemporaryDirectory() as d:
        for name, color, freq in [("a", "red", 440), ("b", "blue", 880)]:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                            "-i", f"color=c={color}:s=320x568:r=30:d=3",
                            "-f", "lavfi", "-i", f"sine=frequency={freq}:d=3",
                            "-shortest", f"{d}/{name}.mp4"], check=True)
        cmd = join_clips(f"{d}/a.mp4", f"{d}/b.mp4", f"{d}/j.mp4",
                         duration=0.2, jl_cut=0.8, dry_run=True)
        graph = " ".join(cmd)
        assert "adelay=" in graph and "amix" in graph
        cmd = join_clips(f"{d}/a.mp4", f"{d}/b.mp4", f"{d}/l.mp4",
                         duration=0.2, jl_cut=-0.8, dry_run=True)
        assert "offset=2.000" in " ".join(cmd)  # picture cuts early for L
