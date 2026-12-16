"""Optional local loopback check. Requires the Russian Vosk model and Piper Irina."""
from nesty.audio.speech import Narrator, available, pronounce
from nesty.audio.voice import command, decoder

COMMANDS = {
    "Открой редактор": "editor",
    "Перейди в редактор": "editor",
    "Давай напишем программу": "editor",
    "Хочу программировать": "editor",
    "Открой среду разработки": "editor",
    "Открой редактор и затем прочитай строку": "editor;line",
    "Где я нахожусь": "where",
    "Создай переменную икс со значением пять": "create:set x to 5",
    "Перенеси строку вниз": "down",
    "Перемести строку вверх": "up",
    "Не запускай программу": None,
}
DISTRACTORS = ("Запусти программу", "Вместе", "Настя", "Прочитай новости",
               "Мама мыла раму", "Курс информатики и программирования",
               "Мои достижения", "Отмени действие", "Пять плюс четыре",
               "Идём домой", "Привет", "Открой курс")


def recognize(pcm, mode, rate):
    engine = decoder(rate, mode)
    chunk = 2 * (rate // 10)
    for offset in range(0, len(pcm), chunk):
        if engine.AcceptWaveform(bytes(pcm[offset:offset+chunk])):
            return command(engine.Result(), mode)
    return command(engine.FinalResult(), mode)


def main():
    if not available():
        raise SystemExit("Для проверки сначала установите голос Ирина.")
    failures = 0
    count = 0
    for phrase in ("Нести", *COMMANDS, *DISTRACTORS):
        audio = bytearray()
        speaker = Narrator(None, pronounce(phrase), False)
        speaker.stream_to(audio.extend)
        if speaker.failed or not audio:
            raise SystemExit("Синтез речи недоступен.")
        audio.extend(bytes(3 * speaker.rate))
        checks = {"wake": "awake" if phrase == "Нести" else None}
        if phrase in COMMANDS:
            checks["command"] = COMMANDS[phrase]
        for mode, expected in checks.items():
            count += 1
            if recognize(audio, mode, speaker.rate) != expected:
                failures += 1
                print(f"Расхождение в режиме {mode} · {phrase}")
    print(f"Проверок {count}, расхождений {failures}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
