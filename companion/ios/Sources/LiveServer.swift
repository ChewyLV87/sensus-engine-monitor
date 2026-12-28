// SPDX-License-Identifier: GPL-3.0-only
import Foundation
import Network
import CryptoKit

/// One fixed, HMAC-authenticated, private IPv4 endpoint, foreground only.
/// HMAC provides authenticity/integrity and freshness, not confidentiality;
/// use a trusted personal hotspot. No VIN, GPS, files or command forwarding.
final class LiveServer {
    private var listener:NWListener?
    private var connections:[ObjectIdentifier:NWConnection]=[:]
    private(set) var code=""
    var status:((String)->Void)?
    var sample:(()->[Int?])?
    private var lastAccepted:TimeInterval=0

    private func mac(_ value:Data)->String{
        let key=SymmetricKey(data:Data(code.utf8))
        return HMAC<SHA256>.authenticationCode(for:value,using:key).map{String(format:"%02x",Int($0))}.joined()
    }
    private func same(_ a:String,_ b:String)->Bool{
        let x=Array(a.utf8),y=Array(b.utf8)
        return x.count==y.count && zip(x,y).reduce(UInt8(0)){$0 | ($1.0 ^ $1.1)}==0
    }
    private func hex(_ s:String,_ n:Int)->Bool{
        s.utf8.count==n && s.utf8.allSatisfy{($0>=48 && $0<=57)||($0>=97 && $0<=102)}
    }
    private func local(_ endpoint:NWEndpoint)->Bool {
        guard case let .hostPort(host,_) = endpoint,case let .ipv4(ip)=host else{return false}
        let a=Array(ip.rawValue);guard a.count==4 else{return false}
        return a[0]==10 || (a[0]==172 && (16...31).contains(a[1])) || (a[0]==192 && a[1]==168)
    }
    func start(){
        stop()
        var rng=SystemRandomNumberGenerator()
        code=(0..<24).map{_ in String(Int.random(in:0...9,using:&rng))}.joined()
        do{
            let l=try NWListener(using:.tcp,on:18765)
            listener=l
            l.stateUpdateHandler={[weak self,weak l] state in
                guard let self,let l,self.listener === l else{return}
                switch state{
                case .ready: self.status?("Phone link ready")
                case .failed(_): self.stop();self.status?("Local network link unavailable")
                case .waiting(_): self.status?("Check Local Network permission")
                default:break
                }
            }
            l.newConnectionHandler={[weak self,weak l] conn in
                guard let self,let l,self.listener === l,self.local(conn.endpoint),self.connections.count<2 else{conn.cancel();return}
                let id=ObjectIdentifier(conn)
                self.connections[id]=conn
                conn.start(queue:.main)
                DispatchQueue.main.asyncAfter(deadline:.now()+3){[weak self,weak conn] in
                    if let self,let conn,self.connections[id] === conn {self.close(conn)}
                }
                self.receive(conn,Data())
            }
            l.start(queue:.main)
            status?("Starting phone link")
        }catch{stop();status?("Local listener unavailable")}
    }
    func stop(){
        listener?.cancel();listener=nil
        for c in connections.values{c.cancel()}
        connections.removeAll();code="";lastAccepted=0
    }
    private func close(_ c:NWConnection){connections.removeValue(forKey:ObjectIdentifier(c));c.cancel()}
    private func receive(_ c:NWConnection,_ old:Data){
        guard old.count<512 else{close(c);return}
        c.receive(minimumIncompleteLength:1,maximumLength:512-old.count){[weak self,weak c] data,_,done,error in
            guard let self,let c,self.connections[ObjectIdentifier(c)] === c else{return}
            var all=old;if let data{all.append(data)}
            guard error==nil,all.count<=512 else{self.close(c);return}
            if all.range(of:Data("\r\n\r\n".utf8)) != nil {self.reply(c,all)}
            else if done{self.close(c)}else{self.receive(c,all)}
        }
    }
    private func reply(_ c:NWConnection,_ request:Data){
        guard !code.isEmpty,let s=String(data:request,encoding:.ascii),s.hasSuffix("\r\n\r\n"),
              let line=s.components(separatedBy:"\r\n").first else{close(c);return}
        let prefix="GET /engine-monitor/live?nonce=",suffix=" HTTP/1.0"
        guard line.hasPrefix(prefix),line.hasSuffix(suffix) else{close(c);return}
        let parts=line.dropFirst(prefix.count).dropLast(suffix.count).components(separatedBy:"&mac=")
        guard parts.count==2,hex(parts[0],32),hex(parts[1],64),
              same(parts[1],mac(Data(("GET\n"+parts[0]+"\n").utf8))) else{close(c);return}
        let now=ProcessInfo.processInfo.systemUptime
        guard now-lastAccepted>=0.25,let readings=sample?(),readings.count==11 else{close(c);return}
        lastAccepted=now
        var body="EMLINK/2 LIVE\nnonce="+parts[0]+"\n"
        for (f,v) in zip(OBDTelemetry.fields,readings){body += f+"="+(v.map{String($0)} ?? "NA")+"\n"}
        body += "mac="+mac(Data(body.utf8))+"\n"
        let header="HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: \(body.utf8.count)\r\n\r\n"
        c.send(content:Data((header+body).utf8),completion:.contentProcessed{[weak self,weak c] _ in if let self,let c{self.close(c)}})
    }
}
