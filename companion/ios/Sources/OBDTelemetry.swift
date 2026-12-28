// SPDX-License-Identifier: GPL-3.0-only
import Foundation

/// Only explicitly supported SAE J1979 current-data PIDs. No raw CAN, UDS,
/// service actions, DTC clearing, arbitrary adapter command input or firmware.
struct OBDTelemetry {
    static let wanted: [UInt8] = [0x05,0x0B,0x0C,0x0D,0x33,0x42,0x5C,0x5E,0x62,0x63]
    static let lengths: [UInt8:Int] = [0x00:4,0x20:4,0x40:4,0x60:4,0x05:1,0x0B:1,0x0C:2,0x0D:1,0x33:1,0x42:2,0x5C:1,0x5E:2,0x62:1,0x63:2]
    static let fields = ["boost","power","torque","coolant","oil","gforce","soot","fuel","oillevel","adblue","supply"]
    private var data: [UInt8:(Double,TimeInterval)] = [:]
    private(set) var supported: Set<UInt8> = []

    static func payload(_ text:String, pid:UInt8) -> [UInt8]? {
        guard let count=lengths[pid] else{return nil}
        var replies:[[UInt8]]=[]
        let echo=String(format:"01%02X",Int(pid))
        for line in text.components(separatedBy:.newlines) {
            let item=line.filter{ !$0.isWhitespace && $0 != ">" }.uppercased()
            if item.isEmpty || item==echo || item=="SEARCHING..." {continue}
            // With headers/spaces off, all positive responses must be exact.
            guard item.count==2*(2+count),item.hasPrefix(String(format:"41%02X",Int(pid))) else{return nil}
            var result:[UInt8]=[]
            let chars=Array(item.dropFirst(4))
            for i in stride(from:0,to:chars.count,by:2){
                guard let b=UInt8(String(chars[i...i+1]),radix:16) else{return nil}
                result.append(b)
            }
            replies.append(result)
        }
        guard let first=replies.first,replies.allSatisfy({$0==first}) else{return nil}
        return first
    }
    mutating func addSupport(_ page:UInt8,_ bytes:[UInt8]){
        guard bytes.count==4 else{return}
        for i in 0..<32 where (bytes[i/8] & (0x80 >> (i%8))) != 0 {
            supported.insert(page+UInt8(i)+1)
        }
    }
    mutating func ingest(_ pid:UInt8,_ bytes:[UInt8]?, now:TimeInterval=ProcessInfo.processInfo.systemUptime){
        guard supported.contains(pid),let b=bytes,b.count==Self.lengths[pid] else{ data.removeValue(forKey:pid);return }
        let a=Double(b[0]);let word=b.count>1 ? a*256+Double(b[1]) : a
        let v:Double
        switch pid {
        case 0x05,0x5C: v=a-40
        case 0x0B,0x0D,0x33: v=a
        case 0x0C: v=word/4
        case 0x42: v=word/1000
        case 0x5E: v=word/20
        case 0x62: v=a-125
        case 0x63: v=word
        default:return
        }
        data[pid]=(v,now)
    }
    func readings(now:TimeInterval=ProcessInfo.processInfo.systemUptime)->[Int?]{
        // A sample from another polling cycle is never maintained indefinitely.
        func get(_ pid:UInt8)->Double?{
            guard let (v,t)=data[pid],now>=t,now-t<=5 else{return nil};return v
        }
        func close(_ a:UInt8,_ b:UInt8)->Bool{
            guard let x=data[a],let y=data[b] else{return false}
            return abs(x.1-y.1)<=2.5
        }
        func milli(_ v:Double?,_ range:ClosedRange<Double>)->Int?{
            guard let v=v,v.isFinite,range.contains(v) else{return nil}
            return Int((v*1000).rounded())
        }
        var result=[Int?](repeating:nil,count:11)
        // Legacy MAP 255 kPa saturates. Do not display it as peak boost.
        if let m=get(0x0B),let b=get(0x33),m<255,b>40,close(0x0B,0x33){
            result[0]=milli((m-b)/100,-1...5)
        }
        if let p=get(0x62),let t=get(0x63),t>0,close(0x62,0x63){
            let torque=p*t/100
            result[2]=milli(torque,-2000...2000)
            if let rpm=get(0x0C),close(0x62,0x0C),close(0x63,0x0C),torque>=0{
                result[1]=milli(torque*rpm/7121,0...1500)
            }
        }
        result[3]=milli(get(0x05),-40...200)
        result[4]=milli(get(0x5C),-40...200)
        // DPF mass, oil level, AdBlue and G-force need verified extra signals.
        if let rate=get(0x5E),let speed=get(0x0D),speed>5,close(0x5E,0x0D){
            result[7]=milli(rate*100/speed,0...200)
        }
        result[10]=milli(get(0x42),0...20) // ECU supply, not battery terminal voltage
        return result
    }
}
