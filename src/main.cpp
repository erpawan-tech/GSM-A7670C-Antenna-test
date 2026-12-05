// A7670C antenna / signal strength test on ESP32-S3
// Wiring: GSM TXD -> GPIO15, GSM RXD -> GPIO18, GND -> GND
#include <Arduino.h>

constexpr int PIN_RX = 15;  // ESP receives from GSM TXD
constexpr int PIN_TX = 18;  // ESP sends to GSM RXD
constexpr uint32_t INTERVAL_MS = 3000;

HardwareSerial modem(1);

// Running statistics of the CSQ RSSI, for comparing antennas/positions
int samples = 0, minDbm = 0, maxDbm = -999;
long sumDbm = 0;

String sendAT(const char *cmd, uint32_t timeoutMs = 2000) {
  while (modem.available()) modem.read();
  modem.print(cmd);
  modem.print("\r");
  String resp;
  uint32_t start = millis();
  while (millis() - start < timeoutMs) {
    while (modem.available()) resp += (char)modem.read();
    if (resp.indexOf("\r\nOK\r\n") >= 0 || resp.indexOf("ERROR") >= 0) break;
    delay(5);
  }
  return resp;
}

// Returns the line starting with prefix, or "" if there is none
String findLine(const String &resp, const char *prefix) {
  int a = resp.indexOf(prefix);
  if (a < 0) return "";
  int b = resp.indexOf('\r', a);
  return resp.substring(a, b < 0 ? resp.length() : b);
}

void query(const char *cmd, const char *prefix) {
  String line = findLine(sendAT(cmd, 5000), prefix);
  Serial.printf("  %-10s %s\n", cmd, line.length() ? line.c_str() : "(no answer / error)");
}

bool findModem() {
  const uint32_t bauds[] = {115200, 9600, 57600, 38400, 19200};
  for (uint32_t baud : bauds) {
    modem.begin(baud, SERIAL_8N1, PIN_RX, PIN_TX);
    delay(100);
    for (int i = 0; i < 3; i++) {
      if (sendAT("AT", 500).indexOf("OK") >= 0) {
        Serial.printf("Modem found at %lu baud\n", (unsigned long)baud);
        return true;
      }
    }
    modem.end();
  }
  return false;
}

// Rating of LTE RSRP (reference signal power)
const char *rating(int rsrp) {
  if (rsrp >= -80) return "EXCELLENT";
  if (rsrp >= -90) return "GOOD";
  if (rsrp >= -100) return "FAIR";
  return "POOR";
}

void printInfo() {
  Serial.println("\n--- Module / SIM / network ---");
  query("AT+CGMM", "A76");
  query("AT+CPIN?", "+CPIN:");
  query("AT+CREG?", "+CREG:");
  query("AT+CEREG?", "+CEREG:");
  query("AT+COPS?", "+COPS:");
  query("AT+CPSI?", "+CPSI:");
  Serial.println("  (registration: ,1 = home  ,5 = roaming  ,2 = searching  ,3 = denied)\n");
}

void measure() {
  String csq = findLine(sendAT("AT+CSQ"), "+CSQ:");
  int rssi = 99, ber = 99;
  if (sscanf(csq.c_str(), "+CSQ: %d,%d", &rssi, &ber) < 1) {
    Serial.println("No CSQ answer - check module power");
    return;
  }
  if (rssi < 0 || rssi > 31) {
    Serial.printf("CSQ %d: NO SIGNAL (check antenna, SIM, coverage)\n", rssi);
    return;
  }

  // Serving cell for this reading: results from different cells/bands are not comparable
  query("AT+CPSI?", "+CPSI:");

  int dbm = -113 + 2 * rssi;
  if (samples == 0 || dbm < minDbm) minDbm = dbm;
  if (dbm > maxDbm) maxDbm = dbm;
  sumDbm += dbm;
  samples++;

  Serial.printf("CSQ %2d/31 | RSSI %4d dBm | min %d avg %ld max %d (n=%d)",
                rssi, dbm, minDbm, sumDbm / samples, maxDbm, samples);

  // LTE quality: +CESQ: rxlev,ber,rscp,ecno,rsrq,rsrp
  String cesq = findLine(sendAT("AT+CESQ"), "+CESQ:");
  int v[6];
  if (sscanf(cesq.c_str(), "+CESQ: %d,%d,%d,%d,%d,%d",
             &v[0], &v[1], &v[2], &v[3], &v[4], &v[5]) == 6) {
    if (v[5] != 255) Serial.printf(" | RSRP %d dBm %s", v[5] - 141, rating(v[5] - 141));
    if (v[4] != 255) Serial.printf(" | RSRQ %.1f dB", v[4] * 0.5 - 20.0);
  }
  Serial.println();
}

bool connected = false;
uint32_t lastMeasure = 0;
int count = 0;

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\n=== A7670C antenna test ===");
  Serial.println("Type an AT command to send it, 'r' to reset statistics");
}

void loop() {
  if (!connected) {
    connected = findModem();
    if (!connected) {
      Serial.println("Modem not responding. Check power, PWRKEY, GND and TXD->15 / RXD->18");
      delay(2000);
      return;
    }
    sendAT("ATE0");
    printInfo();
  }

  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.equalsIgnoreCase("r")) {
      samples = 0;
      sumDbm = 0;
      maxDbm = -999;
      Serial.println("Statistics reset");
    } else if (cmd.length()) {
      Serial.println(sendAT(cmd.c_str(), 10000));
    }
  }

  if (millis() - lastMeasure >= INTERVAL_MS) {
    lastMeasure = millis();
    measure();
    if (++count % 20 == 0) printInfo();
  }
}
