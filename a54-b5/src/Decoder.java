package lv.engine.monitor.bridge.b5;
import java.util.*;
final class Decoder {
 static long read(String text,String header,String service,int bytes){
  String prefix=header+String.format(Locale.US,"%02X",bytes+service.length()/2)+service;
  for(String line:text.toUpperCase(Locale.US).split("[\r\n]")){
   String s=line.replace(" ","").replace("SEARCHING...","");
   if(!s.startsWith(prefix)||s.length()<prefix.length()+bytes*2)continue;
   String hex=s.substring(prefix.length(),prefix.length()+bytes*2);
   if(hex.matches("[0-9A-F]+")&&!hex.matches("F+"))return Long.parseLong(hex,16);
  }
  return -1;
 }
 static double powerPS(double nm,double rpm,long separation){
  if(separation<0||separation>600||rpm<0||rpm>8000||nm< -1000||nm>1500)return Double.NaN;
  return nm*rpm*Math.PI/(30*735.49875);
 }
 static double value(String key,long v){
  if(v<0)return Double.NaN;
  switch(key){
  case "rpm":return v/4.;
  case "ecu_v":return v/1000.;
  case "lph":return v/20.;
  case "coolant":return v*.625-40;
  case "nrcm_direct":case "nrcm_combi":return v/10.;
  case "atf_c":case "atf_measured":return (short)v;
  case "nm8":return ((short)v)/10.;
  case "from_nrcm":case "urea_ecm":case "adblue_l":return v/1000.;
  case "baro":return v;
  default:return Float.intBitsToFloat((int)v);
  }
 }
}
