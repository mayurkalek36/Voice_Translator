import speech_recognition as sr


class AudioCapture:
    def __init__(self, noise_cancellation: bool = True):
        self.noise_cancellation = noise_cancellation
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.energy_threshold = 300
        self.recognizer.pause_threshold = 0.7
        self.recognizer.phrase_threshold = 0.3
        self._calibrated = False

    def calibrate(self) -> None:
        """Run once before listening — avoids repeating on every utterance."""
        if not self.noise_cancellation:
            self._calibrated = True
            return
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1.0)
            self._calibrated = True
        except Exception as exc:
            raise RuntimeError(
                f"Microphone not available: {exc}\n"
                "Check that a mic is connected and PyAudio is installed."
            ) from exc

    def listen(self, timeout: float = 8.0, phrase_time_limit: float = 12.0):
        if not self._calibrated:
            self.calibrate()

        with sr.Microphone() as source:
            return self.recognizer.listen(
                source,
                timeout=timeout,
                phrase_time_limit=phrase_time_limit,
            )

    @property
    def recognizer_instance(self) -> sr.Recognizer:
        return self.recognizer
