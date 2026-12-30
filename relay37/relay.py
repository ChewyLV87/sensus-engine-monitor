"""Engine Monitor 0.37. Private hotspot only. Python 3.9+ and GitHub CLI."""
import base64, datetime, http.server, ipaddress, json, math, os, pathlib, re
import secrets, socket, subprocess, time

NAME = 'sensus-engine-logs'
PORT = 18737
ROOT = pathlib.Path.home() / 'EngineMonitorLogs'
KEYS = set("""ms source linkState infoCode readCount lastDid routeCode rxTotal sentRA tcpMs routeMs frameType endPhase partialBytes btState btError btCount btDid btStep findState findError nativeResult eventCount nativeBusy nativeSeconds eventStatus fuelStatus fuelSamples rawCurrent rawAverage zeroPairs unitCode fuelCode delayed apsFlags mirrorValue configValue apsReads vfMask vfMethods vfSignals countA countB countC methodResult doorTypes typeBits28 fieldBits28 propertyCount28 eventApi sinkApi oilApi mirrorApi bridgeVersion replies polling mode rpm coolant ecu_v atf_c battery_v lph soc baro map_kpa boost fuel_pct gear ecm_rpm ecm_cool engine_temp oil_temp oil_kpa level_a soot_g ecm_map brake_nm isg_nm after29 target_abs boost_abs adblue_l level_b pm_final oil_c oil_mm nm8 ps8 da89_signed pair_ms atf_measured nrcm_direct nrcm_combi from_nrcm urea_ecm""".split())
def validate(raw):
    obj=json.loads(raw)
    if not isinstance(obj,dict) or set(obj)!={'version','rows','methods'} or obj['version']!='0.37.0':raise ValueError()
    rows=obj['rows']
    if not isinstance(rows,list) or not 1<=len(rows)<=120:raise ValueError()
    for x in rows:
        if not isinstance(x,dict) or not {'ms','source'}<=x.keys()<=KEYS:raise ValueError()
        if any(type(n) not in (int,float) or not -1e12<n<1e12 for n in x.values()):raise ValueError()
    methods=obj['methods']
    if not isinstance(methods,list) or len(methods)>16:raise ValueError()
    for item in methods:
        if not isinstance(item,str) or not re.fullmatch(r'(Signal|Slot|Method)  /  [ -~]{1,184}',item):raise ValueError()
    return json.dumps(obj,separators=(',',':'),allow_nan=False).encode()
def gh(*args,data=None):
    cmd=['gh','api','--hostname','github.com',*args]
    if data is not None:cmd+=['--input','-']
    out=subprocess.run(cmd,input=json.dumps(data).encode() if data is not None else b'',stdout=subprocess.PIPE,timeout=18,check=True)
    return json.loads(out.stdout)
def private(repo):
    meta=gh('repos/'+repo)
    if meta['private'] is not True or meta['full_name'].lower()!=repo.lower():
        raise RuntimeError('Expected private repo '+repo+'. Upload stopped.')
def prepare():
    login=gh('user')['login']
    repo=login+'/'+NAME
    print('GitHub:',repo)
    if input('Use or create this PRIVATE log repository? [y/N] ').lower()!='y':raise SystemExit()
    try:private(repo)
    except subprocess.CalledProcessError:
        gh('user/repos','-X','POST',data=dict(name=NAME,private=True,auto_init=True))
        time.sleep(2);private(repo)
    return repo
def upload(repo,file):
    private(repo)
    path='sessions/'+file.name
    result=gh('repos/'+repo+'/contents/'+path,'-X','PUT',data={'message':'Engine Monitor test '+file.stem,'content':base64.b64encode(file.read_bytes()).decode()})
    if result['content']['path']!=path:raise RuntimeError('Missing confirmation')
    print('GitHub OK',path,flush=True)
    file.replace(ROOT/file.name)
def local(ip):
    a=ipaddress.IPv4Address(ip)
    return any(a in ipaddress.ip_network(n) for n in ['10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'])
class Receiver(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def setup(self):
        super().setup();self.connection.settimeout(6)
    def reply(self,status,body):
        self.send_response(status);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_POST(self):
        s=self.server
        if self.path!='/log' or not local(self.client_address[0]) or time.monotonic()>s.until or s.failures>=8 or s.received>=60:
            return self.reply(403,b'closed')
        if not secrets.compare_digest(self.headers.get('X-Session','').encode(),s.pin.encode()):
            s.failures+=1;return self.reply(403,b'pin')
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=350000:raise ValueError()
            data=validate(self.rfile.read(n))
        except (ValueError,TypeError,RecursionError):return self.reply(400,b'invalid')
        s.received+=1
        file=ROOT/'pending'/(datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ-')+secrets.token_hex(4)+'.json')
        tmp=file.with_suffix('.tmp');tmp.write_bytes(data);tmp.replace(file)
        try:upload(s.repo,file)
        except Exception as e:
            print('Saved locally. Restart to retry.',type(e).__name__,flush=True)
            return self.reply(202,b'queued')
        self.reply(201,b'github')
def main():
    repo=prepare()
    (ROOT/'pending').mkdir(parents=True,exist_ok=True)
    for f in sorted((ROOT/'pending').glob('*.json')):
        if re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}\.json',f.name):
            validate(f.read_bytes());upload(repo,f)
    ips=sorted({x[4][0] for x in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET) if local(x[4][0])})
    print('Private Wi-Fi IPs:',ips)
    ip=input('PC Wi-Fi IPv4 (Enter for first): ').strip() or (ips[0] if ips else '')
    if not local(ip):raise ValueError('Private Wi-Fi IPv4 required')
    with http.server.HTTPServer((ip,PORT),Receiver) as s:
        s.pin='%06d'%secrets.randbelow(1000000);s.repo=repo;s.failures=s.received=0
        s.until=time.monotonic()+900;s.timeout=1
        print('Settings > Logs:',ip,' PIN:',s.pin,' / 15 min. Ctrl+C stops.',flush=True)
        while time.monotonic()<s.until and s.failures<8 and s.received<60:s.handle_request()
if __name__=='__main__':main()
