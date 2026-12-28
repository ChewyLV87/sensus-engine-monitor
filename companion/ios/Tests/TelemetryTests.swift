import Foundation
@main struct Tests {
    static func main() {
        var t=OBDTelemetry()
        t.addSupport(0,[0xff,0xff,0xff,0xff])
        t.addSupport(0x20,[0xff,0xff,0xff,0xff])
        t.addSupport(0x40,[0xff,0xff,0xff,0xff])
        t.addSupport(0x60,[0xff,0xff,0xff,0xff])
        precondition(OBDTelemetry.payload("0105\r41 05 84\r>",pid:5)==[132])
        precondition(OBDTelemetry.payload("41 05 84\r41 05 85",pid:5)==nil)
        precondition(OBDTelemetry.payload("7F 01 11",pid:5)==nil)
        let fixture:[(UInt8,[UInt8])]=[(5,[132]),(0x5C,[138]),(0x0B,[222]),(0x33,[100]),(0x62,[225]),(0x63,[0x01,0x90]),(0x0C,[0x2e,0xe0]),(0x0D,[100]),(0x5E,[0,160]),(0x42,[0x30,0xd4])]
        for (pid,bytes) in fixture {
            t.ingest(pid,bytes,now:100)
        }
        let v=t.readings(now:101)
        precondition(v[0]==1220 && v[2]==400000 && v[3]==92000 && v[4]==98000 && v[7]==8000 && v[10]==12500)
        precondition(v[1] != nil && v[5]==nil && v[6]==nil && v[8]==nil && v[9]==nil)
        precondition(t.readings(now:106).allSatisfy{$0==nil})
        t.ingest(0x0B,[255],now:101)
        precondition(t.readings(now:102)[0]==nil)
        t.ingest(5,nil,now:102)
        precondition(t.readings(now:102)[3]==nil)
        print("PASS: standard OBD decoding, calculations, unavailable and stale values")
    }
}
