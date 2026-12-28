// SPDX-License-Identifier: GPL-3.0-only
import SwiftUI
import CoreBluetooth

final class LinkModel:NSObject,ObservableObject,CBCentralManagerDelegate,CBPeripheralDelegate {
    struct Device:Identifiable { let id:UUID;let name:String;let peripheral:CBPeripheral }
    @Published private(set) var devices:[Device]=[]
    @Published private(set) var status="Bluetooth not ready"
    @Published private(set) var phoneStatus="Phone link stopped"
    @Published private(set) var ready=false
    @Published private(set) var scanning=false
    @Published private(set) var busy=false
    @Published private(set) var linked=false
    @Published private(set) var polling=false
    @Published private(set) var code=""
    @Published private(set) var values=[Int?](repeating:nil,count:11)
    private var central:CBCentralManager!
    private var selected:CBPeripheral?
    private var tx:CBCharacteristic?
    private var rx:CBCharacteristic?
    private var timeout:DispatchWorkItem?
    private var generation=0
    private var buffer=Data()
    private var telemetry=OBDTelemetry()
    private var pending:String?
    private var onReply:((String)->Void)?
    private var server=LiveServer()
    private var index=0
    private var errors=0

    // Known Vgate serial layouts; a candidate is accepted only when the
    // selected FD peripheral actually exposes the expected characteristics.
    // 18F0 and the vendor-specific layout are candidates, not a claim that
    // every FD+ firmware exposes them.
    private let layouts:[(CBUUID,CBUUID,CBUUID)]=[
        (CBUUID(string:"18F0"),CBUUID(string:"2AF0"),CBUUID(string:"2AF1")),
        (CBUUID(string:"E7810A71-73AE-499D-8C15-FAA9AEF0C3F2"),CBUUID(string:"BEF8D6C9-9C21-4C9E-B632-BD58C1009F9F"),CBUUID(string:"BEF8D6C9-9C21-4C9E-B632-BD58C1009F9F"))
    ]
    override init(){
        super.init()
        central=CBCentralManager(delegate:self,queue:.main)
        server.status={[weak self] text in self?.phoneStatus=text;self?.code=self?.server.code ?? ""}
        server.sample={[weak self] in
            guard let self,self.polling else{return [Int?](repeating:nil,count:11)}
            return self.telemetry.readings()
        }
    }
    private func arm(_ seconds:Double,_ message:String){
        timeout?.cancel();let g=generation
        let work=DispatchWorkItem{[weak self] in guard let self,self.generation==g else{return};self.cancel(message)}
        timeout=work;DispatchQueue.main.asyncAfter(deadline:.now()+seconds,execute:work)
    }
    private func disarm(){timeout?.cancel();timeout=nil}
    func centralManagerDidUpdateState(_ central:CBCentralManager){
        ready=central.state == .poweredOn
        if ready{if selected==nil && !scanning{status="Ready to find vLinker FD+"}}
        else{cancel(central.state == .unauthorized ? "Bluetooth permission required":"Bluetooth unavailable")}
    }
    func scan(){
        guard ready,selected==nil,!scanning else{return}
        devices=[];scanning=true;status="Finding vLinker FD+..."
        central.scanForPeripherals(withServices:nil,options:[CBCentralManagerScanOptionAllowDuplicatesKey:false])
        let g=generation
        DispatchQueue.main.asyncAfter(deadline:.now()+12){[weak self] in
            guard let self,self.generation==g,self.scanning else{return}
            self.central.stopScan();self.scanning=false;self.status=self.devices.isEmpty ? "No vLinker found":"Choose your adapter"
        }
    }
    func centralManager(_ central:CBCentralManager,didDiscover peripheral:CBPeripheral,advertisementData:[String:Any],rssi RSSI:NSNumber){
        let name=(advertisementData[CBAdvertisementDataLocalNameKey] as? String) ?? peripheral.name ?? ""
        guard scanning,name.lowercased().hasPrefix("vlinker fd"),!devices.contains(where:{$0.id==peripheral.identifier}) else{return}
        devices.append(Device(id:peripheral.identifier,name:name,peripheral:peripheral))
    }
    func connect(_ device:Device){
        guard ready,selected==nil,devices.contains(where:{$0.id==device.id}) else{return}
        central.stopScan();scanning=false;generation+=1
        selected=device.peripheral;busy=true;status="Connecting..."
        central.connect(device.peripheral);arm(15,"Bluetooth connection timed out")
    }
    func centralManager(_ central:CBCentralManager,didConnect peripheral:CBPeripheral){
        guard selected === peripheral else{central.cancelPeripheralConnection(peripheral);return}
        status="Discovering adapter service";peripheral.delegate=self
        peripheral.discoverServices(layouts.map{$0.0});arm(10,"Service discovery timed out")
    }
    func peripheral(_ peripheral:CBPeripheral,didDiscoverServices error:Error?){
        guard selected === peripheral,error==nil,
              let services=peripheral.services else{cancel("Adapter services unavailable");return}
        // Select a matching known Vgate layout, not arbitrary writable GATT.
        for layout in layouts{
            if let service=services.first(where:{$0.uuid==layout.0}){
                peripheral.discoverCharacteristics([layout.1,layout.2],for:service);return
            }
        }
        cancel("No supported Vgate serial service")
    }
    func peripheral(_ peripheral:CBPeripheral,didDiscoverCharacteristicsFor service:CBService,error:Error?){
        guard selected === peripheral,error==nil,let layout=layouts.first(where:{$0.0==service.uuid}),
              let r=service.characteristics?.first(where:{$0.uuid==layout.1 && ($0.properties.contains(.notify)||$0.properties.contains(.indicate))}),
              let t=service.characteristics?.first(where:{$0.uuid==layout.2 && ($0.properties.contains(.write)||$0.properties.contains(.writeWithoutResponse))})
        else{cancel("Known service lacks serial characteristics");return}
        rx=r;tx=t;peripheral.setNotifyValue(true,for:r);arm(8,"Adapter notification setup timed out")
    }
    func peripheral(_ peripheral:CBPeripheral,didUpdateNotificationStateFor characteristic:CBCharacteristic,error:Error?){
        guard selected === peripheral,characteristic === rx,error==nil,characteristic.isNotifying else{cancel("Adapter notification failed");return}
        disarm();busy=false;linked=true;status="Adapter ready — start read-only data"
    }
    func startReadings(){
        guard linked,!polling,pending==nil else{return}
        polling=true;telemetry=OBDTelemetry();errors=0;index=0
        status="Preparing read-only interface"
        // Adapter-only formatting/automatic OBD protocol. No reset, raw CAN
        // headers, arbitrary commands, ECU programming or diagnostic actions.
        initialise(["ATE0","ATL0","ATS0","ATH0","ATSP0"],0)
    }
    private func initialise(_ steps:[String],_ i:Int){
        guard polling else{return}
        if i==steps.count{discover(0);return}
        send(steps[i]){[weak self] reply in
            guard let self else{return}
            let lines=reply.uppercased().components(separatedBy:.newlines).map{$0.trimmingCharacters(in:.whitespacesAndNewlines)}
            guard lines.contains("OK") else{self.cancel("Adapter setup rejected");return}
            self.initialise(steps,i+1)
        }
    }
    private func discover(_ page:UInt8){
        send(String(format:"01%02X",Int(page))){[weak self] reply in
            guard let self else{return}
            if let bits=OBDTelemetry.payload(reply,pid:page){
                self.telemetry.addSupport(page,bits)
                if page<0x60 && self.telemetry.supported.contains(page+0x20){
                    self.discover(page+0x20);return
                }
            }else if page==0{self.cancel("No standard OBD data response");return}
            if !OBDTelemetry.wanted.contains(where:{self.telemetry.supported.contains($0)}){
                self.cancel("No supported dashboard PIDs");return
            }
            self.status="Reading supported OBD-II data";self.cycle()
        }
    }
    private func cycle(){
        guard polling,linked else{return}
        let pids=OBDTelemetry.wanted.filter{telemetry.supported.contains($0)}
        guard !pids.isEmpty else{cancel("No supported metrics");return}
        let pid=pids[index%pids.count];index=(index+1)%pids.count
        send(String(format:"01%02X",Int(pid))){[weak self] reply in
            guard let self else{return}
            let bytes=OBDTelemetry.payload(reply,pid:pid)
            self.telemetry.ingest(pid,bytes);self.values=self.telemetry.readings()
            self.errors=bytes==nil ? self.errors+1:0
            if self.errors>=3{self.cancel("Three invalid responses — stopped");return}
            let g=self.generation
            DispatchQueue.main.asyncAfter(deadline:.now()+0.22){[weak self] in
                guard let self,self.generation==g else{return};self.cycle()
            }
        }
    }
    private func send(_ command:String,_ callback:@escaping(String)->Void){
        let allowed=["ATE0","ATL0","ATS0","ATH0","ATSP0","0100","0120","0140","0160"]+OBDTelemetry.wanted.map{String(format:"01%02X",Int($0))}
        guard polling,pending==nil,allowed.contains(command),let p=selected,let t=tx else{cancel("Read-only command rejected");return}
        let kind:CBCharacteristicWriteType=t.properties.contains(.write) ? .withResponse:.withoutResponse
        guard kind == .withResponse || p.canSendWriteWithoutResponse else{cancel("Adapter not ready for next read");return}
        buffer.removeAll(keepingCapacity:true);pending=command;onReply=callback
        p.writeValue(Data((command+"\r").utf8),for:t,type:kind)
        arm(5,"OBD response timed out — stopped")
    }
    func peripheral(_ p:CBPeripheral,didWriteValueFor characteristic:CBCharacteristic,error:Error?){
        if p === selected,characteristic === tx,error != nil{cancel("Adapter write failed")}
    }
    func peripheral(_ p:CBPeripheral,didUpdateValueFor characteristic:CBCharacteristic,error:Error?){
        guard p === selected,characteristic === rx,pending != nil else{return}
        guard error==nil,let part=characteristic.value,buffer.count+part.count<=512 else{cancel("Invalid OBD response");return}
        buffer.append(part)
        guard let end=buffer.firstIndex(of:62) else{return} // ELM prompt >
        let raw=buffer[..<end]
        guard let reply=String(data:raw,encoding:.ascii) else{cancel("Invalid OBD text");return}
        disarm();pending=nil;buffer.removeAll();let action=onReply;onReply=nil;action?(reply)
    }
    func startPhone(){
        guard polling,linked,code.isEmpty else{return}
        server.start();code=server.code
    }
    func stopPhone(){server.stop();code="";phoneStatus="Phone link stopped"}
    func centralManager(_ central:CBCentralManager,didFailToConnect peripheral:CBPeripheral,error:Error?){
        if selected === peripheral{cancel("Connection failed")}
    }
    func centralManager(_ central:CBCentralManager,didDisconnectPeripheral peripheral:CBPeripheral,error:Error?){
        if selected === peripheral{cancel("Disconnected")}
    }
    func cancel(_ message:String="Disconnected"){
        generation+=1;disarm();stopPhone()
        if central.state == .poweredOn{
            central.stopScan()
            if let p=selected{p.delegate=nil;central.cancelPeripheralConnection(p)}
        }
        selected=nil;rx=nil;tx=nil;pending=nil;onReply=nil;buffer.removeAll()
        telemetry=OBDTelemetry();values=[Int?](repeating:nil,count:11)
        devices=[];busy=false;linked=false;scanning=false;polling=false;status=message
    }
}

@main struct EngineMonitorLink:App{
    @StateObject private var model=LinkModel()
    @Environment(\.scenePhase) private var phase
    var body:some Scene{
        WindowGroup{
            NavigationStack{
                ScrollView{
                    VStack(alignment:.leading,spacing:15){
                        Text(model.status).font(.headline)
                        Text("Parked test only. Close VTools before connecting. Standard read-only OBD data; no ECU settings are changed.").font(.subheadline).foregroundStyle(.secondary)
                        Button("Find adapter"){model.scan()}.buttonStyle(.borderedProminent).disabled(!model.ready || model.scanning || model.busy || model.linked)
                        ForEach(model.devices){device in
                            Button(device.name){model.connect(device)}.buttonStyle(.bordered).disabled(model.busy || model.linked)
                        }
                        Button("Start read-only data"){model.startReadings()}.buttonStyle(.bordered).disabled(!model.linked || model.polling)
                        Button("Start phone link"){model.startPhone()}.buttonStyle(.borderedProminent).disabled(!model.polling || !model.code.isEmpty)
                        Text(model.phoneStatus)
                        if !model.code.isEmpty{
                            Text("IHU → Settings → Link: enter your phone hotspot IPv4 and this 24-digit code.")
                            Text(model.code).font(.system(.body,design:.monospaced)).textSelection(.enabled)
                            Text("Private session code; do not share. Keep this app in foreground.").font(.caption).foregroundStyle(.secondary)
                            Button("Stop phone link"){model.stopPhone()}.buttonStyle(.bordered)
                        }
                        ForEach(0..<OBDTelemetry.fields.count,id:\.self){i in
                            HStack{
                                Text(OBDTelemetry.fields[i]);Spacer()
                                Text(model.values[i].map{String(format:"%.2f",Double($0)/1000)} ?? "N/A").monospacedDigit()
                            }
                        }
                        Button("Disconnect / Stop"){model.cancel()}.buttonStyle(.bordered).disabled(!model.scanning && !model.busy && !model.linked)
                    }.padding()
                }.navigationTitle("Engine Monitor Link")
                    .onChange(of:phase){value in if value == .background{model.cancel("Foreground session ended")}}
            }
        }
    }
}
