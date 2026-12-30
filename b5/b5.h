#pragma once
namespace b5 {
typedef unsigned char (*ByteGetter)(void*);
static int code(HANDLE h,const wchar_t* name){
 if(!h)return -1;
 return GetProcAddressW(h,name)?1:0;
}
static void check(QObject *r){
 HANDLE core=LoadLibraryW(L"coredll.dll");
 signals24::ModuleLookup lookup=core?(signals24::ModuleLookup)GetProcAddressW(core,L"GetModuleHandleW"):0;
 HANDLE nd=lookup?lookup(L"NDeviceLib.dll"):0;
 HANDLE aps=lookup?lookup(L"AppSettingLib.dll"):0;
 // Inspect only imported interfaces. Never install a process-wide callback.
 signaltest::prop(r,"eventApi",code(nd,L"?DoAction@NSubCpuEvent@@UAAXPAVNEventHandler@@@Z"));
 signaltest::prop(r,"sinkApi",code(nd,L"??0NSubCpuEventCallback@@QAA@XZ"));
 signaltest::prop(r,"oilApi",code(aps,L"?GetOilLevelSensor@APS_SharedMemoryCarConfigGetter@@QAAEXZ"));
 signaltest::prop(r,"mirrorApi",code(aps,L"?GetAvgFuelConsumption@APS_SharedMemoryUserDataPersonalSettingsGetter@@QAAHXZ"));
 if(core)FreeLibrary(core);
}
static int read(HANDLE h,const wchar_t *key){
 ByteGetter get=h?(ByteGetter)GetProcAddressW(h,key):0;
 return get&&signaltest::fuel.active?(int)get(signaltest::fuel.space):-1;
}
static void units(QObject*r){
 HANDLE core=LoadLibraryW(L"coredll.dll");
 signals24::ModuleLookup lookup=core?(signals24::ModuleLookup)GetProcAddressW(core,L"GetModuleHandleW"):0;
 HANDLE mod=lookup?lookup(L"AppSettingLib.dll"):0;
 signaltest::prop(r,"unitCode",read(mod,L"?GetFuelConsumptionUnit@APS_UserDataSetting@@QAAEXZ"));
 signaltest::prop(r,"fuelCode",read(mod,L"?GetFuelType@APS_UserDataSetting@@QAAEXZ"));
 if(core)FreeLibrary(core);
}
}
