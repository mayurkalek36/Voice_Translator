import re

from linguasync.constants import EMOTION_LABELS

_HAPPY = re.compile(
    r"\b(great|awesome|wonderful|happy|love|excited|fantastic|amazing|joy|glad)\b",
    re.I,
)
_SAD = re.compile(
    r"\b(sad|sorry|unfortunately|miss|cry|depressed|upset|lonely|grief)\b",
    re.I,
)
_ANGRY = re.compile(
    r"\b(angry|mad|furious|hate|annoyed|frustrated|outraged|damn)\b",
    re.I,
)


class EmotionDetector:
    """Lightweight text-based emotion tagging for translated speech styling."""

    def detect(self, text: str) -> str:
        if not text or not text.strip():
            return "neutral"

        scores = {
            "happy": len(_HAPPY.findall(text)),
            "sad": len(_SAD.findall(text)),
            "angry": len(_ANGRY.findall(text)),
        }
        best = max(scores, key=scores.get)
        if scores[best] == 0:
            return "neutral"
        return best

    def tts_hint(self, emotion: str) -> str:
        hints = {
            "happy": "Speak with warm, upbeat tone.",
            "sad": "Speak gently and empathetically.",
            "angry": "Speak with firm, controlled intensity.",
            "neutral": "Speak naturally and clearly.",
        }
        return hints.get(emotion, hints["neutral"])

    @staticmethod
    def label_emoji(emotion: str) -> str:
        return {
            "happy": "😊",
            "sad": "😢",
            "angry": "😠",
            "neutral": "😐",
        }.get(emotion, "😐")
