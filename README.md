# A7670C LTE Antenna Comparison (ESP32-S3)

Firmware and logging tools to compare cellular antennas on a **SIMCom A7670C** LTE module, using an **ESP32-S3** to read signal values over AT commands.

**Result:** the paddle antenna (Antenna 2) beat the flat FPC antenna (Antenna 1) by **9.5 dB on band 3** and **3 dB on band 8**, and was about level on band 40. Full method and data: [A7670C_Antenna_Test_Report.pdf](A7670C_Antenna_Test_Report.pdf).

![PlatformIO](https://img.shields.io/badge/PlatformIO-F5822A?style=flat&logo=platformio&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/ESP32--S3-E7352C?style=flat&logo=espressif&logoColor=white)
![C++](https://img.shields.io/badge/C++-00599C?style=flat&logo=cplusplus&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)

## How it works

```
Cell tower ──> Antenna (none / 1 / 2) ──> A7670C ──UART (AT commands)──> ESP32-S3 ──USB serial──> PC (Python logger)
```

The firmware finds the modem's baud rate, then every 3 s reads:

| Value | Command | Meaning |
| --- | --- | --- |
| RSRP (dBm) | `AT+CESQ` | Power of the LTE cell's reference signal: the main measure of antenna strength |
| RSRQ (dB) | `AT+CESQ` | Signal quality against noise, interference and cell load |
| RSSI (dBm) | `AT+CSQ` | Total power in the band, including noise |
| Serving cell | `AT+CPSI?` | Band and cell ID, so only same-cell readings are compared |

It also keeps running min / average / max statistics, rates RSRP (Excellent ≥ −80, Good ≥ −90, Fair ≥ −100 dBm, else Poor), and passes any typed AT command straight to the modem.

## Results (band sweep, same cell per band)

| Band | No antenna | Antenna 1 (flat) | Antenna 2 (paddle) | Antenna 2 vs 1 |
| --- | --- | --- | --- | --- |
| B3 (1800 MHz) | −101.0 | −98.5 | −89.0 | **+9.5 dB** |
| B8 (900 MHz) | −95.0 | −77.0 | −74.0 | **+3 dB** |
| B40 (2300 MHz) | −106.0 | −96.0 | −95.0 | +1 dB (about level) |

RSRP in dBm, median of one 30 s reading per band; closer to zero is better. Each value comes from a single run at one spot, so treat differences under ~1.5 dB as noise. Raw CSV logs for every run are in [`results/`](results).

## Hardware

| Item | Detail |
| --- | --- |
| Cellular module | SIMCom A7670C |
| Controller | ESP32-S3 DevKitC |
| Wiring | Module TXD → GPIO15, module RXD → GPIO18, common GND |
| UART | 115200 baud, 8N1 (auto-detected) |

## Usage

**Firmware** (PlatformIO; set your COM port in `platformio.ini`):

```bash
pio run -t upload && pio device monitor
```

Type an AT command and press Enter to send it; type `r` to reset the statistics.

**Logging** (close the serial monitor first; needs `pip install pyserial`):

```bash
python tools/log_antenna.py 2 --minutes 5 --port COM18   # one antenna, timed run to CSV
python tools/band_sweep.py antenna2                       # lock each LTE band in turn, then restore the module's bands
```

## Repository layout

```
src/main.cpp                ESP32-S3 firmware: modem detection, signal readings, statistics
tools/log_antenna.py        logs one antenna run to CSV, summarised per serving cell
tools/band_sweep.py         sweeps B1, B3, B5, B8, B40, B41 and restores the band setting
results/                    raw CSV logs from every test
A7670C_Antenna_Test_Report.pdf   method, results and limitations
```

## License

[MIT](LICENSE) (c) 2026 Pawan Singh.
