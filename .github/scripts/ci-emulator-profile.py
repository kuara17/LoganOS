from pathlib import Path
import os

api = os.environ["LOGANOS_CI_API"]
profiles = {
    "26": ("1080", "1920", "420", "portrait"),
    "35": ("1280", "720", "160", "landscape"),
}
values = dict(zip(("hw.lcd.width", "hw.lcd.height", "hw.lcd.density", "hw.initialOrientation"), profiles[api]))
values.update({"hw.keyboard": "yes", "hw.ramSize": "2048", "hw.cpu.ncore": "2"})
avd = Path(os.environ.get("ANDROID_AVD_HOME", Path.home() / ".android/avd")) / "loganos-ci.avd/config.ini"
lines = [line for line in avd.read_text(encoding="utf-8").splitlines()
         if line.partition("=")[0].strip() not in values]
if not any(f"system-images/android-{api}/default/x86_64" in line for line in lines if line.startswith("image.sysdir.")):
    raise SystemExit("AVD does not use the accepted default AOSP image")
settings = [f"{key}={value}" for key, value in values.items()]
avd.write_text("\n".join(lines + settings) + "\n", encoding="utf-8", newline="\n")
print(f"API {api} AOSP AVD: " + ", ".join(settings))
