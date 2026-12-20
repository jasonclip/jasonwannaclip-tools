# Reframe Vertical

Convert horizontal footage to 1080x1920 without losing the action.

## Modes

- `crop` — fill 9:16, cropped around a focus point. Best for dialogue and
  close-ups. Use `clipper focus` or `--auto-focus` to place the crop on the
  main face.
- `blur` — full 16:9 frame over a blurred fill. Best for cinematic wide
  shots, trailers, and scenes where cropping would cut characters out.
- `fit` — letterbox on black. Use only when the campaign asks for it.
- `split` — two stacked halves. Best for two-speaker reactions.

## Safe zones

- Keep faces and captions away from the right-side action buttons and the
  bottom description area on Shorts/TikTok.
- Captions sit around 65-78% of frame height.
- Check the first frame: the hook must read instantly on a phone.

## Commands

```bash
clipper focus footage.mp4 --start 12 --end 47
clipper render footage.mp4 --out clip.mp4 --start 12 --end 47 --auto-focus
clipper render trailer.mp4 --out clip.mp4 --mode blur
```
