package lv.engine.monitor.bridge.b5;
class Test {
 public static void main(String[] args) throws Exception {
  assert Decoder.read("SEARCHING...\r18 DA F1 10 03 41 0D 00\r","18DAF110","410D",1)==0;
  assert Decoder.read("NO DATA","18DAF110","410D",1)==-1;
  assert Decoder.value("adblue_l",Decoder.read("1E C6 0E 80 07 62 E4 31 00 00 29 CB","1EC60E80","62E431",4))==10.699;
  assert Decoder.value("coolant",Decoder.read("1E C6 0E 80 04 62 D9 9A 7E","1EC60E80","62D99A",1))==38.75;
  assert Decoder.value("oil_c",0x421f2fae)>39.79;
  assert Decoder.value("atf_measured",0xfff6)==-10;
  assert Decoder.value("nrcm_direct",107)==10.7;
  assert Double.isNaN(Decoder.powerPS(20,800,601));
  assert Math.abs(Decoder.powerPS(69,2995,192)-29.424)<0.02;
  if(args.length>0){
   int n=0;double lo=0,hi=0;
   for(String line:java.nio.file.Files.readAllLines(java.nio.file.Paths.get(args[0]))){
    String[] cols=line.split(",");
    double nm=Decoder.value("nm8",Long.decode(cols[0]));
    assert nm==Double.parseDouble(cols[1])/10.;
    double ps=Decoder.powerPS(nm,Double.parseDouble(cols[2]),Long.parseLong(cols[3]));
    assert Double.isFinite(ps);
    lo=Math.min(lo,nm);hi=Math.max(hi,nm);n++;
   }
   System.out.println(n+" samples: "+lo+" to "+hi+" Nm");
  }
  System.out.println("decoder OK");
 }
}
