package lv.engine.monitor.bridge;
class Test {
 public static void main(String[] args) {
  assert Decoder.read("SEARCHING...\r18 DA F1 10 03 41 0D 00\r","18DAF110","410D",1)==0;
  assert Decoder.read("NO DATA","18DAF110","410D",1)==-1;
  assert Decoder.value("adblue_l",Decoder.read("1E C6 0E 80 07 62 E4 31 00 00 29 CB","1EC60E80","62E431",4))==10.699;
  assert Decoder.value("coolant",Decoder.read("1E C6 0E 80 04 62 D9 9A 7E","1EC60E80","62D99A",1))==38.75;
  assert Decoder.value("oil_c",0x421f2fae)>39.79;
  System.out.println("decoder OK");
 }
}
