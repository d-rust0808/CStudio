"""The one way to level sound with ffmpeg here."""


def loudnorm(target: float, peak: float, extra: str = "") -> str:
    """ffmpeg's loudnorm, followed by a clock counted from the samples.

    loudnorm stamps its last block about 0.1 s late. Whatever cuts or joins by time after it then loses that much
    sound, passage after passage: three finished films had the voice run seconds ahead of the picture.
    """
    return f"loudnorm=I={target}:TP={peak}{extra},aresample=48000,asetpts=N/SR/TB"
