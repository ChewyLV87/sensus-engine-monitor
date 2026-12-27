// SPDX-License-Identifier: GPL-3.0-only
// First-stage BLE connection UI. Does not read/write adapter characteristics,
// communicate with an ECU, or expose a network listener.
import SwiftUI
import CoreBluetooth

final class LinkModel: NSObject, ObservableObject, CBCentralManagerDelegate, CBPeripheralDelegate {
    struct Device: Identifiable {
        let id: UUID
        let name: String
        let peripheral: CBPeripheral
    }

    @Published private(set) var devices: [Device] = []
    @Published private(set) var status = "Bluetooth not ready"
    @Published private(set) var ready = false
    @Published private(set) var scanning = false
    @Published private(set) var busy = false
    @Published private(set) var linked = false

    private var central: CBCentralManager!
    private var selected: CBPeripheral?
    private var scanTimer: DispatchWorkItem?
    private var linkTimer: DispatchWorkItem?

    override init() {
        super.init()
        // All delegate callbacks and UI state updates run on the main queue.
        central = CBCentralManager(delegate: self, queue: .main)
    }

    func centralManagerDidUpdateState(_ central: CBCentralManager) {
        ready = central.state == .poweredOn
        if ready {
            if selected == nil && !scanning { status = "Ready to find vLinker FD+" }
            return
        }
        stopScan()
        linkTimer?.cancel()
        linkTimer = nil
        selected = nil
        linked = false
        busy = false
        devices = []
        switch central.state {
        case .unauthorized: status = "Bluetooth permission required"
        case .unsupported: status = "Bluetooth LE unsupported"
        case .poweredOff: status = "Turn on Bluetooth"
        default: status = "Bluetooth not ready"
        }
    }

    func scan() {
        guard ready, selected == nil, !scanning else { return }
        devices = []
        scanning = true
        status = "Finding vLinker FD+..."
        // FD+ firmware variants may advertise different names.
        central.scanForPeripherals(withServices: nil,
                                   options: [CBCentralManagerScanOptionAllowDuplicatesKey: false])
        let timeout = DispatchWorkItem { [weak self] in
            guard let self, self.scanning else { return }
            self.stopScan()
            self.status = self.devices.isEmpty ? "No vLinker found" : "Choose your adapter"
        }
        scanTimer = timeout
        DispatchQueue.main.asyncAfter(deadline: .now() + 12, execute: timeout)
    }

    private func stopScan() {
        scanTimer?.cancel()
        scanTimer = nil
        if scanning && central.state == .poweredOn { central.stopScan() }
        scanning = false
    }

    func centralManager(_ central: CBCentralManager, didDiscover peripheral: CBPeripheral,
                        advertisementData: [String: Any], rssi RSSI: NSNumber) {
        guard scanning else { return }
        let name = (advertisementData[CBAdvertisementDataLocalNameKey] as? String)
                   ?? peripheral.name ?? ""
        guard name.lowercased().hasPrefix("vlinker fd"),
              !devices.contains(where: { $0.id == peripheral.identifier }) else { return }
        // Display only; no Bluetooth identifiers are persisted or logged.
        devices.append(Device(id: peripheral.identifier, name: name, peripheral: peripheral))
    }

    func connect(_ device: Device) {
        guard ready, selected == nil,
              devices.contains(where: { $0.id == device.id }) else { return }
        stopScan()
        selected = device.peripheral
        busy = true
        linked = false
        status = "Connecting..."
        central.connect(device.peripheral)
        let timeout = DispatchWorkItem { [weak self] in
            guard let self, self.busy, self.selected?.identifier == device.id else { return }
            self.cancel()
            self.status = "Connection timed out"
        }
        linkTimer = timeout
        DispatchQueue.main.asyncAfter(deadline: .now() + 15, execute: timeout)
    }

    func centralManager(_ central: CBCentralManager, didConnect peripheral: CBPeripheral) {
        guard selected?.identifier == peripheral.identifier else {
            central.cancelPeripheralConnection(peripheral)
            return
        }
        linkTimer?.cancel()
        linkTimer = nil
        busy = false
        linked = true
        status = "Bluetooth connected — no vehicle data"
        peripheral.delegate = self
        peripheral.discoverServices(nil)
    }

    func peripheral(_ peripheral: CBPeripheral, didDiscoverServices error: Error?) {
        guard selected?.identifier == peripheral.identifier, linked else { return }
        if error == nil {
            status = "Connected • \(peripheral.services?.count ?? 0) GATT services • no telemetry"
        } else {
            status = "Connected • service discovery failed"
        }
    }

    func centralManager(_ central: CBCentralManager, didFailToConnect peripheral: CBPeripheral,
                        error: Error?) {
        guard selected?.identifier == peripheral.identifier else { return }
        finish("Connection failed")
    }

    func centralManager(_ central: CBCentralManager, didDisconnectPeripheral peripheral: CBPeripheral,
                        error: Error?) {
        guard selected?.identifier == peripheral.identifier else { return }
        finish("Disconnected")
    }

    private func finish(_ message: String) {
        linkTimer?.cancel()
        linkTimer = nil
        selected?.delegate = nil
        selected = nil
        busy = false
        linked = false
        status = message
    }

    func cancel() {
        stopScan()
        if let peripheral = selected, central.state == .poweredOn {
            central.cancelPeripheralConnection(peripheral)
        }
        finish(ready ? "Disconnected" : "Bluetooth unavailable")
        devices = []
    }
}

@main
struct EngineMonitorLink: App {
    @StateObject private var model = LinkModel()
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            NavigationStack {
                VStack(alignment: .leading, spacing: 16) {
                    HStack {
                        Circle().fill(model.linked ? Color.green : Color.secondary)
                            .frame(width: 11, height: 11)
                        Text(model.status).font(.headline)
                    }
                    Text("Connect to your own vLinker FD+ while parked. This build checks the Bluetooth link only.")
                        .font(.subheadline).foregroundStyle(.secondary)
                    Button("Find adapter") { model.scan() }
                        .buttonStyle(.borderedProminent)
                        .disabled(!model.ready || model.scanning || model.busy || model.linked)
                    if model.scanning { ProgressView("Searching...") }
                    ScrollView {
                        ForEach(model.devices) { device in
                            Button {
                                model.connect(device)
                            } label: {
                                HStack {
                                    Image(systemName: "dot.radiowaves.left.and.right")
                                    Text(device.name)
                                    Spacer()
                                    Image(systemName: "chevron.right")
                                }.padding(12)
                            }
                            .buttonStyle(.bordered)
                            .disabled(model.busy || model.linked)
                        }
                    }
                    Button("Disconnect / Stop") { model.cancel() }
                        .buttonStyle(.bordered)
                        .disabled(!model.scanning && !model.busy && !model.linked)
                }
                .padding()
                .navigationTitle("Engine Monitor Link")
                .onChange(of: phase) { value in
                    if value == .background { model.cancel() }
                }
            }
        }
    }
}
