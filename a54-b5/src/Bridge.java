package lv.engine.monitor.bridge.b5;
import android.app.Activity;
import android.bluetooth.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;
import java.io.*;
import java.net.*;
import java.security.SecureRandom;
import org.json.JSONObject;

public class Bridge extends Activity {
 LinearLayout box; Spinner ips; TextView state,report; Session session;
 TextView label(String s,int size,int color){
  TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(color);v.setPadding(0,20,0,20);box.addView(v);return v;
 }
 void button(String text,Runnable f){
  Button b=new Button(this);b.setText(text);b.setOnClickListener(v->f.run());box.addView(b,-1,-2);
 }
 public void onCreate(Bundle b){
  super.onCreate(b);ScrollView sc=new ScrollView(this);box=new LinearLayout(this);
  box.setOrientation(1);box.setPadding(45,48,45,48);sc.setBackgroundColor(0xff08121c);sc.addView(box);setContentView(sc);
  label("ENGINE MONITOR   /   B5",26,-1);label("A54   /   Wi-Fi bridge      0.31",18,0xff75e4c4);
  label("Use a private hotspot. Parked test only.\nSelect the phone’s local IPv4 address.",16,0xffcedce9);
  ips=new Spinner(this);box.addView(ips,-1,130);
  button("Refresh addresses",this::refresh);
  button("Test Wi-Fi only",()->start(false));
  button("Start vLinker FD+  •  120 s",()->start(true));
  button("Stop",this::stop);
  state=label("Ready",21,0xff75e4c4);report=label("",16,-1);refresh();
 }
 void refresh(){
  stop();List<String> addrs=new ArrayList<>();
  try{for(NetworkInterface n:Collections.list(NetworkInterface.getNetworkInterfaces()))
   for(InetAddress a:Collections.list(n.getInetAddresses()))
    if(a instanceof Inet4Address && a.isSiteLocalAddress())addrs.add(a.getHostAddress());
  }catch(Exception e){state.setText(e.toString());}
  ips.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,addrs));
  if(addrs.isEmpty())state.setText("Enable hotspot, then refresh");
 }
 void start(boolean live){
  stop();if(ips.getSelectedItem()==null){state.setText("Refresh addresses first");return;}
  if(live&&checkSelfPermission("android.permission.BLUETOOTH_CONNECT")!=0){
   requestPermissions(new String[]{"android.permission.BLUETOOTH_CONNECT"},1);state.setText("Allow Nearby devices, then tap Start again");return;
  }
  getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
  session=new Session(ips.getSelectedItem().toString(),live);session.run();
 }
 void stop(){
  Session s=session;session=null;if(s!=null)new Thread(s::close).start();
  getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
  state.setText("Stopped");report.setText("");
 }
 protected void onPause(){stop();super.onPause();}
 class Session {
  final String ip;final boolean live;final String code=String.valueOf(100000+new SecureRandom().nextInt(900000));
  volatile boolean closed; volatile ServerSocket server; volatile BluetoothSocket bt;
  volatile int requests; volatile String status="WIFI TEST";volatile long deadline;
  final long end=SystemClock.elapsedRealtime()+120000;
  Map<String,Double> values=new HashMap<>();Map<String,Long> times=new HashMap<>();
  Session(String address,boolean use){ip=address;live=use;if(live)status="CONNECTING";}
  long now(){return SystemClock.elapsedRealtime();}
  synchronized void close(){
   closed=true;
   try{if(server!=null)server.close();}catch(Exception ignored){}
   try{if(bt!=null)bt.close();}catch(Exception ignored){}
  }
  void finish(String msg){close();runOnUiThread(()->{if(session==this){stop();state.setText(msg);}});}
  synchronized JSONObject snapshot()throws Exception{
   JSONObject data=new JSONObject();long t=now();
   for(String k:values.keySet())if(t-times.get(k)<(k.startsWith("nrcm_")||k.equals("from_nrcm")||k.equals("urea_ecm")?30000:12000))data.put(k,values.get(k));
   return new JSONObject().put("version",31).put("state",status).put("data",data);
  }
  void run(){
   new Thread(()->{
    try{
     ServerSocket ss=new ServerSocket();server=ss;if(closed){ss.close();return;}
     ss.setReuseAddress(true);ss.bind(new InetSocketAddress(InetAddress.getByName(ip),18707),3);
     if(live)new Thread(()->{try{readCar();}catch(Exception e){if(!closed)finish("OBD: "+e.getMessage());}}).start();
     while(!closed)try(Socket c=ss.accept()){
      c.setSoTimeout(750);InputStream in=c.getInputStream();StringBuilder line=new StringBuilder();boolean ok=false;
      for(int i=0;i<4096;i++){int x=in.read();if(x<0)break;if(x=='\r')continue;
       if(x=='\n'){if(line.length()==0)break;if(!ok){if(!line.toString().startsWith("GET /"+code+" HTTP/1."))break;ok=true;}line.setLength(0);}
       else line.append((char)x);
      }
      if(!ok||closed)continue;
      byte[] body=snapshot().toString().getBytes("UTF-8");
      OutputStream out=c.getOutputStream();out.write(("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: "+body.length+"\r\n\r\n").getBytes("US-ASCII"));out.write(body);requests++;
     }catch(IOException e){if(ss.isClosed())break;}
    }catch(Exception e){if(!closed)finish("Wi-Fi: "+e.getMessage());}
   }).start();
   new Thread(()->{
    while(!closed){
     long t=now();if(t>=end){finish("Test ended");return;}
     long limit=deadline;if(limit>0&&t>limit){finish("OBD timeout");return;}
     try{String info=snapshot().getJSONObject("data").toString(1);
      runOnUiThread(()->{if(session==this){state.setText(ip+"   •   PIN "+code+"\n"+status+"   /   "+((end-t)/1000)+" s");report.setText("Wi-Fi replies   "+requests+"\n"+info);}});
     }catch(Exception ignored){}SystemClock.sleep(400);
    }
   }).start();
  }
  String ask(String cmd)throws Exception{
   if(closed)throw new IOException("Stopped");
   deadline=now()+6000;bt.getOutputStream().write((cmd+"\r").getBytes("US-ASCII"));
   StringBuilder b=new StringBuilder();InputStream in=bt.getInputStream();
   while(b.length()<1024){int v=in.read();if(v<0)break;if(v=='>'){deadline=0;return b.toString();}b.append((char)v);}
   throw new IOException("Incomplete reply");
  }
  void config(String commands)throws Exception{
   for(String s:commands.split(" "))if(!ask(s).contains("OK"))throw new IOException(s+" rejected");
  }
  synchronized void save(String k,double d){
   if(Double.isFinite(d)){values.put(k,d);times.put(k,now());}
   else{values.remove(k);times.remove(k);}
  }
  double get(String key,String rx,String cmd,int n,double min,double max)throws Exception{
   String service=cmd.startsWith("01")?"41"+cmd.substring(2):"62"+cmd.substring(2);
   double d=Decoder.value(key,Decoder.read(ask(cmd),rx,service,n));
   if(d>=min&&d<=max){save(key,d);return d;}
   return Double.NaN;
  }
  void readCar()throws Exception{
   BluetoothAdapter a=getSystemService(BluetoothManager.class).getAdapter();
   if(a==null||!a.isEnabled())throw new IOException("Turn Bluetooth on");
   BluetoothDevice target=null;
   for(BluetoothDevice d:a.getBondedDevices())if("vLinker FD-Android".equalsIgnoreCase(d.getName())){
    if(target!=null)throw new IOException("Multiple vLinkers");target=d;}
   if(target==null)throw new IOException("Pair vLinker FD-Android first");
   deadline=now()+12000;bt=target.createRfcommSocketToServiceRecord(UUID.fromString("00001101-0000-1000-8000-00805F9B34FB"));
   if(closed){bt.close();return;}bt.connect();status="SETUP";ask("ATI");
   config("ATD ATE0 ATL0 ATS1 ATH1 ATD0 ATCAF1 ATAR ATTP7");
   String rx="18DAF110",ecm="1EC60E80",tcm="1EC64E80",nr="1EC7AE80";
   long nextSlow=0;int nrMiss=0;
   while(!closed){
    config("ATAR ATCP18 ATSHDB33F1");
    long speed=Decoder.read(ask("010D"),rx,"410D",1);
    if(speed!=0)throw new IOException(speed<0?"No speed data":"Moving, test stopped");
    get("rpm",rx,"010C",2,0,8000);get("ecu_v",rx,"0142",2,5,30);
    get("lph",rx,"015E",2,0,180);get("baro",rx,"0133",1,50,120);
    config("ATCP1D ATSHD01630 ATCRA1EC60E80");
    get("coolant",ecm,"22D99A",1,-40,170);get("oil_c",ecm,"22DA2C",4,-60,220);
    get("oil_mm",ecm,"22DA63",4,0,200);get("adblue_l",ecm,"22E431",4,0,60);
    get("oil_kpa",ecm,"22DA60",4,0,2000);get("soot_g",ecm,"22DAE2",4,0,300);
    get("map_kpa",ecm,"22D995",4,10,650);
    boolean slow=now()>=nextSlow;
    if(slow){
     get("from_nrcm",ecm,"22E42F",4,0,60);get("urea_ecm",ecm,"22E430",4,0,60);
    }
    get("brake_nm",ecm,"22DABC",4,-1000,1500);
    double rev=get("ecm_rpm",ecm,"22DA48",4,0,8000);long revAt=now();
    config("ATSHD01632 ATCRA1EC64E80");
    long raw=Decoder.read(ask("22DA89"),tcm,"62DA89",2);
    long dt=now()-revAt;
    double nm=Decoder.value("nm8",raw);
    synchronized(this){
     double ps=Decoder.powerPS(nm,rev,dt);
     save("nm8",nm>=-1000&&nm<=1500?nm:Double.NaN);
     save("ps8",ps);
     save("pair_ms",raw>=0&&Double.isFinite(rev)?dt:Double.NaN);
     save("da89_signed",raw>=0?(short)raw:Double.NaN);
    }
    get("atf_c",tcm,"22DA3B",2,-50,200);
    get("atf_measured",tcm,"22DA60",2,-50,200);
    status="SAMPLING";
    if(slow){
     nextSlow=now()+12000;
     if(nrMiss<2){
      config("ATSHD0163D ATCRA1EC7AE80");
      double a1=get("nrcm_direct",nr,"22D981",2,0,60);
      double a2=get("nrcm_combi",nr,"22D982",2,0,60);
      nrMiss=Double.isNaN(a1)&&Double.isNaN(a2)?nrMiss+1:0;
     }
    }
    status="SAMPLING";SystemClock.sleep(250);
   }
  }
 }
}
