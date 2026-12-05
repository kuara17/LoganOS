# LoganOS

**OEM-style Android digital cockpit for Renault & Dacia vehicles.**  
**Renault ve Dacia araçları için OEM tarzı Android dijital kokpit.**

LoganOS is an independent Android application project focused on an in-vehicle digital cockpit, OBD-II vehicle data, trip-computer functions and maintenance tracking.

LoganOS; araç içi dijital kokpit, OBD-II araç verileri, sürüş bilgisayarı ve bakım takibi üzerine geliştirilen bağımsız bir Android uygulamasıdır.

> **Current version / Güncel sürüm:** `v1.0.0-beta.4.22.13`  
> **Release channel / Sürüm kanalı:** Beta — active development / geliştirme devam ediyor.

## Download / İndir

The latest published beta release includes an Android APK and supporting verification files:

- **[Download latest beta APK](https://github.com/kuara17/LoganOS/releases/download/v1.0.0-beta.4.22.13/LoganOS-v1.0.0-beta.4.22.13-release.apk)**
- [Release notes and all assets](https://github.com/kuara17/LoganOS/releases/tag/v1.0.0-beta.4.22.13)
- [All releases](https://github.com/kuara17/LoganOS/releases)

This is a beta build, not a stable production release. Review the release notes and verify device/vehicle compatibility before installation.

Bu sürüm beta sürümüdür; kararlı nihai sürüm değildir. Kurulumdan önce sürüm notlarını okuyun ve cihaz/araç uyumluluğunu kontrol edin.

## Features / Özellikler

- **Digital cockpit / Dijital kokpit:** Android tabanlı araç içi gösterge ve bilgi arayüzü.
- **OBD-II data / OBD-II verileri:** Supported live vehicle parameters, depending on ECU, protocol and adapter.
- **Trip computer / Sürüş bilgisayarı:** Driving and trip information.
- **Maintenance tracking / Bakım takibi:** Optional maintenance items with configurable distance and time intervals.
- **Maintenance indicator / Bakım göstergesi:** A cockpit wrench indicator for upcoming or overdue maintenance.
- **Database migration / Veritabanı:** DB v8 migration designed to preserve existing v7 records.

### Maintenance behavior in beta 4.22.13

According to the published release notes:
- Users can choose which maintenance items to track.
- Distance and time intervals can be edited in Settings.
- The wrench indicator in Standard and Premium Drive cockpits opens Maintenance and Service.
- Editing intervals requires a stable live OBD connection and a fresh 0 km/h reading.
- Recording a service visit requires a fresh stopped OBD reading and park declarations.

## Compatibility / Uyumluluk

Actual functionality depends on:
- Android version and device hardware;
- vehicle model, engine and ECU;
- supported OBD-II protocol and adapter;
- the live data/PIDs supported by the vehicle and application.

LoganOS development has included testing with Renault/Dacia-oriented vehicle configurations, but this does not guarantee compatibility with every Renault or Dacia model. Check release notes and test your specific configuration.

## Source code / Kaynak kod

The repository includes the current source archive:

- `LoganOS_4.22.13_BAKIM_SERVIS_KAYNAK.zip`

[Browse the repository](https://github.com/kuara17/LoganOS) · [View source archive](https://github.com/kuara17/LoganOS/blob/main/LoganOS_4.22.13_BAKIM_SERVIS_KAYNAK.zip)

## Safety / Güvenlik

- Keep your attention on the road. Do not operate the application or read the screen while driving.
- OBD-II readings are informational and are not a substitute for professional diagnosis.
- Use diagnostic adapters according to their manufacturer's instructions.
- Beta software may contain defects; do not rely on it as the sole source for safety-critical vehicle information.

## Project website / Proje sitesi

[LoganOS project website](https://kuara17.github.io/LoganOS/) — the site will become available after GitHub Pages is enabled for the `docs/` folder on the `main` branch.

## Search terms

LoganOS, Renault, Dacia, Dacia Logan, Android digital cockpit, OEM digital cockpit, OBD2, OBD-II, trip computer, vehicle dashboard, car maintenance, araç içi multimedya, sürüş bilgisayarı, araç bakım takibi.
