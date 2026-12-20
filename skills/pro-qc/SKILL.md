# Pro QC / Delivery Check

Measure the encoded file, not the timeline. A render exit code is not
proof. Run before every post/submit:

    clipper qc clip.mp4 --platform tiktok --pro --contact-sheet sheet.jpg
    clipper doctor   # machine FFmpeg capability check

Gates: black >= 0.1s, freeze >= 1s, silence >= 1s, integrated loudness
-18..-12 LUFS, true peak <= -1 dBTP, first-frame mean luma >= 38
(feed poster), plus base 9:16/resolution/duration/fps checks.
Review the contact sheet by eye: hook readable, captions inside safe
zones, no cut-off text, crop keeps faces, end card intact.
Keep a receipt per clip: command, grade/chain, QC numbers, permission
basis, campaign terms snapshot. Fail = fix and re-measure, never post.
