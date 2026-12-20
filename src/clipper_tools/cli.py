from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .highlight import find_candidates
from .ledger import add_campaign, add_clip, connect, log_warmup, report
from .media import probe, silence_ranges
from .qc import qc_clip
from .render import RenderOptions, render_clip
from .subtitles import STYLES, transcript_to_ass, transcript_to_srt
from .transcribe import load_transcript, save_transcript, transcribe
from .pro import (AUDIO_CHAINS, GRADES, TRANSITIONS, detect_beats, doctor,
                  join_clips, pack_transcript, qc_pro, tighten_silence)
from .story import plan_story
from .vision import detect_face_box, detect_focus


def _print(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clipper",
        description="Jasonwannaclip clipper toolkit: transcribe, find highlights, "
        "burn karaoke captions, reframe to 9:16, render, QC, and track earnings.",
    )
    parser.add_argument("--version", action="version", version=f"clipper {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("probe", help="Inspect a media file")
    p.add_argument("file")

    p = sub.add_parser("transcribe", help="Transcribe with word timestamps (faster-whisper)")
    p.add_argument("file")
    p.add_argument("--model", default="small", help="tiny|base|small|medium|large-v3")
    p.add_argument("--language", default="en")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    p.add_argument("--out", default=None, help="Transcript JSON output path")

    p = sub.add_parser("highlights", help="Rank clip candidates from a transcript JSON")
    p.add_argument("transcript")
    p.add_argument("--min", type=float, default=15.0, dest="min_seconds")
    p.add_argument("--max", type=float, default=45.0, dest="max_seconds")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--keywords", default="", help="Comma-separated campaign keywords")

    p = sub.add_parser("story", help="Plan one contiguous story-arc segment (no internal cuts)")
    p.add_argument("transcript")
    p.add_argument("--target", type=float, default=43.0, help="Target seconds")
    p.add_argument("--keywords", default="", help="Comma-separated story keywords")

    p = sub.add_parser("captions", help="Build karaoke ASS (or SRT) captions from a transcript")
    p.add_argument("transcript")
    p.add_argument("--style", default="hormozi", choices=sorted(STYLES))
    p.add_argument("--hook", default=None)
    p.add_argument("--hook-seconds", type=float, default=3.0)
    p.add_argument("--start", type=float, default=0.0, help="Clip start offset in the source")
    p.add_argument("--mask-profanity", action="store_true")
    p.add_argument("--accent", default="", help="Comma-separated keywords to accent gold")
    p.add_argument("--margin-v", type=int, default=None, help="Caption MarginV override")
    p.add_argument("--face-y", type=float, default=None, help="Normalized face center Y for face-aware caption placement")
    p.add_argument("--face-h", type=float, default=0.25)
    p.add_argument("--video", default=None, help="Detect face (YuNet) from this video for caption Y")
    p.add_argument("--srt", action="store_true")
    p.add_argument("--out", required=True)

    p = sub.add_parser("focus", help="Detect the main face position for smart cropping")
    p.add_argument("file")
    p.add_argument("--engine", default="auto", choices=["auto", "yunet", "haar"])
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--end", type=float, default=None)

    p = sub.add_parser("silence", help="List silent ranges in a clip")
    p.add_argument("file")
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--end", type=float, default=None)

    p = sub.add_parser("render", help="Render a vertical clip with effects")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--end", type=float, default=None)
    p.add_argument("--platform", default="shorts", choices=["shorts", "tiktok", "reels"])
    p.add_argument("--mode", default="crop", choices=["crop", "blur", "fit", "split"])
    p.add_argument("--focus-x", type=float, default=0.5)
    p.add_argument("--focus-y", type=float, default=0.5)
    p.add_argument("--auto-focus", action="store_true", help="Detect face position first (vision extra)")
    p.add_argument("--subtitles", default=None, help="ASS subtitle file to burn in")
    p.add_argument("--zoom", type=float, default=1.0, help="Slow punch-in, e.g. 1.12")
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--color-pop", action="store_true")
    p.add_argument("--preset", default=None, choices=["guideline", "cinematic-trailer"], help="guideline: clean story cut; cinematic-trailer: warm grade, vignette, letterbox")
    p.add_argument("--grade", default=None, choices=sorted(GRADES), help="Pro color grade preset")
    p.add_argument("--lut", default=None, help=".cube 3D LUT file (tetrahedral)")
    p.add_argument("--grain", type=int, default=0, help="Coarse film grain 1-20")
    p.add_argument("--audio-chain", default=None, choices=sorted(AUDIO_CHAINS), help="Pro audio mastering chain")
    p.add_argument("--tonemap", default="auto", choices=["auto", "hable", "mobius", "reinhard", "off"], help="HDR->SDR tonemap when source is HDR")
    p.add_argument("--no-loudnorm", action="store_true")
    p.add_argument("--bgm", default=None, help="Background music file, ducked under dialogue")
    p.add_argument("--bgm-volume", type=float, default=0.12)
    p.add_argument("--watermark", default=None)
    p.add_argument("--crf", type=int, default=18)
    p.add_argument("--dry-run", action="store_true", help="Print the FFmpeg command only")

    p = sub.add_parser("make", help="Full pipeline: transcribe → highlights → captions → render → QC")
    p.add_argument("file")
    p.add_argument("--out-dir", default="output")
    p.add_argument("--model", default="small")
    p.add_argument("--language", default="en")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    p.add_argument("--min", type=float, default=15.0, dest="min_seconds")
    p.add_argument("--max", type=float, default=45.0, dest="max_seconds")
    p.add_argument("--limit", type=int, default=3, help="How many top clips to render")
    p.add_argument("--style", default="hormozi", choices=sorted(STYLES))
    p.add_argument("--mode", default="crop", choices=["crop", "blur", "fit", "split"])
    p.add_argument("--platform", default="shorts", choices=["shorts", "tiktok", "reels"])
    p.add_argument("--zoom", type=float, default=1.08)
    p.add_argument("--keywords", default="")
    p.add_argument("--mask-profanity", action="store_true")

    p = sub.add_parser("join", help="Join two clips with an xfade transition + audio crossfade")
    p.add_argument("first")
    p.add_argument("second")
    p.add_argument("--out", required=True)
    p.add_argument("--transition", default="fade", choices=sorted(TRANSITIONS))
    p.add_argument("--duration", type=float, default=0.5)
    p.add_argument("--jl-cut", type=float, default=0.0, help="J-cut +seconds (audio leads) / L-cut -seconds (audio lingers)")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("tighten", help="Cut dead air keeping a breathing margin (30ms splice fades)")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--margin", type=float, default=0.2)
    p.add_argument("--noise-db", type=float, default=-35.0)
    p.add_argument("--min-silence", type=float, default=0.6)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("beats", help="Detect BPM, beat grid and onsets for cut-on-the-beat")
    p.add_argument("file")

    p = sub.add_parser("pack", help="Packed transcript for agent reasoning (~12KB)")
    p.add_argument("transcript")
    p.add_argument("--out", default=None)

    p = sub.add_parser("doctor", help="Check FFmpeg capabilities on this machine")

    p = sub.add_parser("grades", help="List pro grade presets, audio chains and transitions")

    p = sub.add_parser("qc", help="Validate a rendered clip before posting")
    p.add_argument("file")
    p.add_argument("--platform", default="shorts", choices=["shorts", "tiktok", "reels"])
    p.add_argument("--pro", action="store_true", help="Delivery QC: black/freeze/silence/loudness/first-frame")
    p.add_argument("--contact-sheet", default=None, help="Write a contact sheet JPG (with --pro)")

    p = sub.add_parser("campaign", help="Add a campaign to the ledger")
    p.add_argument("--db", default="clipper.db")
    p.add_argument("--name", required=True)
    p.add_argument("--platform", required=True)
    p.add_argument("--rate", type=float, required=True, help="USD per 1,000 verified views")
    p.add_argument("--budget", type=float, default=None)
    p.add_argument("--min-payout", type=float, default=None)
    p.add_argument("--max-per-clip", type=float, default=None)
    p.add_argument("--paid-countries", default=None)
    p.add_argument("--deadline", default=None)
    p.add_argument("--brief-url", default=None)

    p = sub.add_parser("clip", help="Add a clip to the ledger")
    p.add_argument("--db", default="clipper.db")
    p.add_argument("--title", required=True)
    p.add_argument("--platform", required=True)
    p.add_argument("--campaign-id", type=int, default=None)
    p.add_argument("--source", default=None)
    p.add_argument("--permission", default=None)
    p.add_argument("--post-url", default=None)
    p.add_argument("--views", type=int, default=0)
    p.add_argument("--verified-views", type=int, default=0)
    p.add_argument("--rate", type=float, default=None)
    p.add_argument("--status", default="draft")

    p = sub.add_parser("warmup", help="Log an account warm-up session")
    p.add_argument("--db", default="clipper.db")
    p.add_argument("--account", required=True)
    p.add_argument("--platform", required=True)
    p.add_argument("--date", required=True, help="YYYY-MM-DD")
    p.add_argument("--minutes", type=int, default=25)
    p.add_argument("--feed-in-niche", type=int, default=None)
    p.add_argument("--feed-total", type=int, default=None)
    p.add_argument("--actions", default=None)
    p.add_argument("--notes", default=None)

    p = sub.add_parser("report", help="Ledger report: clips, earnings estimate, warm-up")
    p.add_argument("--db", default="clipper.db")

    p = sub.add_parser("serve", help="Run the local web dashboard")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--db", default="clipper.db")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "probe":
            info = probe(args.file)
            _print(vars(info) | {"is_vertical": info.is_vertical})
        elif args.command == "transcribe":
            transcript = transcribe(
                args.file, model=args.model, language=args.language, device=args.device
            )
            out = args.out or f"{Path(args.file).stem}.transcript.json"
            save_transcript(transcript, out)
            _print({"transcript": out, "segments": len(transcript.segments),
                    "words": len(transcript.words), "language": transcript.language})
        elif args.command == "highlights":
            transcript = load_transcript(args.transcript)
            keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
            candidates = find_candidates(
                transcript, min_seconds=args.min_seconds, max_seconds=args.max_seconds,
                limit=args.limit, keywords=keywords,
            )
            _print([c.to_dict() for c in candidates])
        elif args.command == "story":
            transcript = load_transcript(args.transcript)
            keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
            _print(plan_story(transcript, target_seconds=args.target, keywords=keywords))
        elif args.command == "captions":
            transcript = load_transcript(args.transcript)
            content = (
                transcript_to_srt(transcript, clip_start=args.start)
                if args.srt
                else transcript_to_ass(
                    transcript, args.style, hook=args.hook,
                    hook_seconds=args.hook_seconds, clip_start=args.start,
                    mask_profanity=args.mask_profanity,
                    accent_words=[w.strip() for w in args.accent.split(',') if w.strip()],
                    margin_v=args.margin_v, face_h=args.face_h,
                    face_y=(detect_face_box(args.video).y if args.video else args.face_y),
                )
            )
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(content, encoding="utf-8")
            _print({"captions": args.out, "style": args.style})
        elif args.command == "focus":
            box = detect_face_box(args.file, start=args.start, end=args.end, engine=args.engine)
            _print(vars(box))
        elif args.command == "silence":
            duration = (args.end - args.start) if args.end else None
            ranges = silence_ranges(args.file, start=args.start, duration=duration)
            _print([{"start": round(s + args.start, 3), "end": round(e + args.start, 3)}
                    for s, e in ranges])
        elif args.command == "render":
            focus_x, focus_y = args.focus_x, args.focus_y
            if args.auto_focus:
                point = detect_focus(args.file, start=args.start, end=args.end)
                focus_x, focus_y = point.x, point.y
                print(f"Auto-focus: x={focus_x} y={focus_y} confidence={point.confidence}",
                      file=sys.stderr)
            preset_filters = []
            if args.preset == "cinematic-trailer":
                preset_filters = ["eq=contrast=1.05:saturation=1.12:brightness=0.015",
                                  "colorbalance=rs=0.05:bs=-0.05:rh=0.03:bh=-0.03",
                                  "vignette=PI/5",
                                  "drawbox=x=0:y=0:w=iw:h=70:color=black@0.92:t=fill",
                                  "drawbox=x=0:y=ih-70:w=iw:h=70:color=black@0.92:t=fill"]
            elif args.preset == "guideline":
                preset_filters = ["eq=saturation=1.08:contrast=1.03"]
            command = render_clip(
                args.file, args.out,
                RenderOptions(
                    start=args.start, end=args.end, platform=args.platform, mode=args.mode,
                    focus_x=focus_x, focus_y=focus_y, subtitles=args.subtitles,
                    zoom=args.zoom, speed=args.speed, color_pop=args.color_pop,
                    loudnorm=not args.no_loudnorm, bgm=args.bgm, extra_video_filters=preset_filters,
                    bgm_volume=args.bgm_volume, watermark=args.watermark, crf=args.crf,
                    grade=args.grade, lut=args.lut, grain=args.grain, audio_chain=args.audio_chain, tonemap=args.tonemap,
                ),
                dry_run=args.dry_run,
            )
            if args.dry_run:
                print(" ".join(command))
            else:
                _print(qc_clip(args.out, args.platform))
        elif args.command == "make":
            out_dir = Path(args.out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            transcript = transcribe(
                args.file, model=args.model, language=args.language, device=args.device
            )
            transcript_path = save_transcript(transcript, out_dir / "transcript.json")
            keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
            candidates = find_candidates(
                transcript, min_seconds=args.min_seconds, max_seconds=args.max_seconds,
                limit=args.limit, keywords=keywords,
            )
            results = []
            for index, candidate in enumerate(candidates, 1):
                ass_path = out_dir / f"clip-{index:02d}.ass"
                ass_path.write_text(
                    transcript_to_ass(
                        transcript, args.style, hook=candidate.hook,
                        clip_start=candidate.start, mask_profanity=args.mask_profanity,
                    ),
                    encoding="utf-8",
                )
                clip_path = out_dir / f"clip-{index:02d}.mp4"
                render_clip(
                    args.file, clip_path,
                    RenderOptions(
                        start=candidate.start, end=candidate.end, platform=args.platform,
                        mode=args.mode, subtitles=str(ass_path), zoom=args.zoom,
                    ),
                )
                results.append({
                    "clip": str(clip_path), "candidate": candidate.to_dict(),
                    "qc": qc_clip(clip_path, args.platform),
                })
            _print({"transcript": str(transcript_path), "clips": results})
        elif args.command == "join":
            command = join_clips(args.first, args.second, args.out,
                                 transition=args.transition, duration=args.duration, jl_cut=args.jl_cut,
                                 dry_run=args.dry_run)
            if args.dry_run:
                print(" ".join(command))
            else:
                _print(qc_clip(args.out))
        elif args.command == "tighten":
            _print(tighten_silence(args.file, args.out, margin=args.margin,
                                   noise_db=args.noise_db,
                                   min_silence=args.min_silence,
                                   dry_run=args.dry_run))
        elif args.command == "beats":
            _print(detect_beats(args.file))
        elif args.command == "pack":
            packed = pack_transcript(load_transcript(args.transcript))
            if args.out:
                Path(args.out).write_text(packed, encoding="utf-8")
                _print({"packed": args.out, "chars": len(packed)})
            else:
                print(packed, end="")
        elif args.command == "doctor":
            _print(doctor())
        elif args.command == "grades":
            _print({"grades": {k: v["use"] for k, v in GRADES.items()},
                    "audio_chains": {k: v["use"] for k, v in AUDIO_CHAINS.items()},
                    "transitions": TRANSITIONS})
        elif args.command == "qc":
            if args.pro:
                _print(qc_pro(args.file, args.platform, contact_sheet=args.contact_sheet))
            else:
                _print(qc_clip(args.file, args.platform))
        elif args.command == "campaign":
            connection = connect(args.db)
            campaign_id = add_campaign(
                connection, name=args.name, platform=args.platform, rate_per_1k=args.rate,
                budget_remaining=args.budget, min_payout=args.min_payout,
                max_per_clip=args.max_per_clip, paid_countries=args.paid_countries,
                deadline=args.deadline, brief_url=args.brief_url,
            )
            _print({"campaign_id": campaign_id})
        elif args.command == "clip":
            connection = connect(args.db)
            clip_id = add_clip(
                connection, campaign_id=args.campaign_id, title=args.title,
                source=args.source, permission_basis=args.permission,
                platform=args.platform, post_url=args.post_url, views=args.views,
                verified_views=args.verified_views, rate_per_1k=args.rate, status=args.status,
            )
            _print({"clip_id": clip_id})
        elif args.command == "warmup":
            connection = connect(args.db)
            warmup_id = log_warmup(
                connection, account=args.account, platform=args.platform,
                session_date=args.date, minutes=args.minutes,
                feed_in_niche=args.feed_in_niche, feed_total=args.feed_total,
                actions=args.actions, notes=args.notes,
            )
            _print({"warmup_id": warmup_id})
        elif args.command == "report":
            _print(report(connect(args.db)))
        elif args.command == "serve":
            from .web import serve

            serve(host=args.host, port=args.port, db=args.db)
        return 0
    except Exception as error:  # noqa: BLE001 - CLI boundary
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
